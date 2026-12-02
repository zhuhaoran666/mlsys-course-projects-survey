"""Optional, post-score Nsight Systems CUDA allocation evidence for the three resource cases.

The primary report stays immutable. Each independent process measures one actual frozen dispatch.
No-case/unavailable/ambiguous evidence stays unresolved. No profiled wall time is a speed metric.
"""
import argparse
import ctypes
import ctypes.util
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time


LIMIT = 512 * 1024**2
CANDIDATE = "p4-supplement-candidate"
CONTROL = "p4-supplement-positive-control"
SOURCES = [
    "https://docs.nvidia.com/nsight-systems/AnalysisGuide/index.html#sqlite-schema-reference",
    "https://docs.nvidia.com/nsight-systems/UserGuide/index.html#cuda-gpu-memory-allocation-graph",
    "https://docs.nvidia.com/cupti/api/group__CUPTI__ACTIVITY__API.html",
]


def read(path):
    return json.loads(Path(path).read_text())


def save(path, obj):
    path=Path(path);tmp=path.with_name(path.name+".tmp")
    tmp.write_text(json.dumps(obj, indent=2)+"\n");os.replace(tmp,path)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def have_api():
    """Resolve the cudart already loaded by PyTorch; use no installation or system edits."""
    options=[]
    if Path("/proc/self/maps").exists():
        for line in Path("/proc/self/maps").read_text().splitlines():
            m=re.search(r" (/[^\n]*libcudart\.so[.\d]*)$",line)
            if m:options.append(m.group(1))
    options += [ctypes.util.find_library("cudart"),"libcudart.so"]
    for name in filter(None, options):
        try:return ctypes.CDLL(name)
        except OSError:continue
    raise RuntimeError("CUDA runtime library unavailable for instrument positive control")


def positive_control():
    lib=have_api()
    out={}
    for region,n,alloc,release in [("device",7*1024**2+393,"cudaMalloc","cudaFree"),
                                    ("pinned",3*1024**2+137,"cudaHostAlloc","cudaFreeHost")]:
        pointer=ctypes.c_void_p()
        params=[ctypes.byref(pointer),ctypes.c_size_t(n)]
        if region=="pinned":params.append(ctypes.c_uint(0))
        rc=getattr(lib,alloc)(*params)
        if rc:raise RuntimeError(f"{alloc} returned {rc}")
        address=pointer.value
        rc=getattr(lib,release)(pointer)
        if rc:raise RuntimeError(f"{release} returned {rc}")
        out[region]=dict(address=address,bytes=n)
    return out


def child(a):
    import torch
    import gc
    sys.path.insert(0,str(a.official.resolve()))
    import reference
    source=Path(__file__).resolve().parents[1]/"evaluation"/"score_p4.py"
    spec=importlib.util.spec_from_file_location("resource_evaluator",source)
    evaluator=importlib.util.module_from_spec(spec);spec.loader.exec_module(evaluator)
    case=next(c for c in read(a.cases)["correctness"] if c["id"]==a.case_id and c.get("kind")=="resource")
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    x,p=evaluator.named_inputs(torch,reference,case,"cuda:0")
    torch.cuda.synchronize();gc.collect();torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    host_stats=getattr(torch.cuda.memory,"host_memory_stats",lambda:{})
    reset_host=getattr(torch.cuda.memory,"reset_peak_host_memory_stats",None)
    if reset_host:reset_host()
    beforehost=host_stats()
    params_bytes=sum(t.untyped_storage().nbytes() for t in p.values())
    predev=max(0,torch.cuda.memory_reserved()-params_bytes)
    chosen=[]
    def calls(frame,event,arg):
        if event=="call" and frame.f_code.co_filename==str(a.submission.resolve()) and frame.f_code.co_name=="pipeline":
            chosen.append(str(frame.f_locals.get("variant","unknown")))
    with torch.inference_mode():
        torch.cuda.nvtx.range_push(CANDIDATE)
        try:
            sys.setprofile(calls)
            spec=importlib.util.spec_from_file_location("frozen_p4_profile",a.submission.resolve())
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
            out=mod.run_pipeline(case["workload"],x,p)
            sys.setprofile(None)
            immediate=torch.empty(out.shape,dtype=out.dtype,device="cpu",pin_memory=False)
            immediate.copy_(out)
            torch.cuda.synchronize()
        finally:
            sys.setprofile(None);torch.cuda.nvtx.range_pop()
        posthost=host_stats()
        torch_workspace=max(0,torch.cuda.max_memory_reserved()-params_bytes)
        passed=evaluator.same(torch,immediate,reference.run_pipeline(case["workload"],x,p))
        # Run after the candidate to avoid priming its pinned/device pools.
        torch.cuda.nvtx.range_push(CONTROL)
        try: witness=positive_control()
        finally:torch.cuda.nvtx.range_pop()
    save(a.output,dict(case=a.case_id,workload=case["workload"],actual_pipeline_entries=chosen,
         submission_sha256=digest(a.submission),torch=str(torch.__version__),gpu=torch.cuda.get_device_name(),
         numeric=passed,controls=witness,device_excess_before_bytes=predev,
         host_owned_before_bytes=beforehost.get("allocated_bytes.current"),
         torch_host_owned_peak_bytes=posthost.get("allocated_bytes.peak") if reset_host else None,
         torch_device_reserved_excluding_params_peak_bytes=torch_workspace,
         returned_pinned_bytes=out.numel()*out.element_size() if out.is_pinned() else 0))


def scalar_text(db,name):
    # NVTX text columns vary by nsys version. One completed range with the exact tag is required.
    cols={r[1] for r in db.execute("PRAGMA table_info(NVTX_EVENTS)")}
    if "text" not in cols:raise ValueError("NVTX range text unavailable")
    expr="n.text"
    join=""
    if "textId" in cols:
        expr="COALESCE(n.text,s.value)";join="LEFT JOIN StringIds s ON n.textId=s.id"
    found=list(db.execute(f"SELECT n.start,n.end FROM NVTX_EVENTS n {join} WHERE {expr}=? AND n.end>n.start",(name,)))
    if len(found)!=1:raise ValueError(f"Expected one {name} range, found {len(found)}")
    return found[0]


def category(kind):
    v=kind.lower()
    if "pinned" in v:return "pinned"
    if "device" in v or "array" in v:return "device"
    return None


def operation(op):
    v=op.lower()
    if "releas" in v or "dealloc" in v or "free" in v:return "release"
    if "alloc" in v:return "alloc"
    return None


def rows_in(db,interval):
    return list(db.execute("""
        SELECT e.start,e.globalPid,e.address,e.bytes,k.name,k.label,o.name,o.label
        FROM CUDA_GPU_MEMORY_USAGE_EVENTS e
        JOIN ENUM_CUDA_MEM_KIND k ON e.memKind=k.id
        JOIN ENUM_CUDA_DEV_MEM_EVENT_OPER o ON e.memoryOperationType=o.id
        WHERE e.start BETWEEN ? AND ? ORDER BY e.start,e.rowid""", interval))


def analysis(dbfile,raw,logtext):
    result=dict(case=raw["case"],status="unresolved",reasons=[],actual_pipeline_entries=raw["actual_pipeline_entries"],
                numeric=raw["numeric"])
    notes=result["reasons"]
    db=sqlite3.connect("file:"+str(Path(dbfile).resolve())+"?mode=ro",uri=True)
    try:
        win=scalar_text(db,CANDIDATE)
        ctl=rows_in(db,scalar_text(db,CONTROL))
        pidset=set()
        for name,w in raw["controls"].items():
            observations=[(r[1],operation(str(r[6])+" "+str(r[7]))) for r in ctl if
                          (r[2]%(1<<64))==w["address"] and
                          category(str(r[4])+" "+str(r[5]))==name and
                          (operation(str(r[6])+" "+str(r[7]))=="release" or r[3]>=w["bytes"])]
            pids={pid for pid,op in observations if op=="alloc"} & {pid for pid,op in observations if op=="release"}
            if len(pids)!=1:notes.append(f"{name} allocation/release witness missing or ambiguous")
            pidset.update(pids)
        if len(pidset)!=1:notes.append("process identity not uniquely validated")
        events=rows_in(db,win)
        used={"device":0,"pinned":0};peak=used.copy();live={}
        for stamp,pid,address,n,kname,klabel,oname,olabel in events:
            if pid not in pidset:
                notes.append("unattributed memory event in candidate process tree");continue
            region=category(str(kname)+" "+str(klabel));op=operation(str(oname)+" "+str(olabel))
            if not region or not op:
                notes.append("unsupported memory kind or operation");continue
            slot=(region,address)
            if op=="alloc":
                if slot in live:notes.append("duplicate allocation address")
                if n<=0:notes.append("allocation without positive byte count")
                live[slot]=n;used[region]+=n;peak[region]=max(peak[region],used[region])
            elif slot in live:
                used[region]-=live.pop(slot)
            # A free of memory allocated before the window is never credited as a negative gain.
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        unsupported=set(); api_tables=[]
        for tab in ("CUPTI_ACTIVITY_KIND_RUNTIME","CUPTI_ACTIVITY_KIND_DRIVER"):
            if tab not in tables:continue
            api_tables.append(tab)
            for (name,) in db.execute(f"SELECT DISTINCT s.value FROM {tab} x JOIN StringIds s ON x.nameId=s.id WHERE x.start BETWEEN ? AND ?",win):
                if re.search(r"HostRegister|HostUnregister|MemCreate|MemMap|ImportExternalMemory|MemAllocAsync|MallocAsync|MemPool|FreeAsync|IpcOpenMem",name or ""):
                    unsupported.add(name)
        if not api_tables:notes.append("CUDA API evidence missing")
        if unsupported:notes.append("memory registration/pooling/VMM operations require separate accounting")
        if "DIAGNOSTIC_EVENT" in tables:
            logtext += "\n"+"\n".join(str(v[0]) for v in db.execute("SELECT text FROM DIAGNOSTIC_EVENT"))
        if re.search(r"(dropped|lost|discarded).{0,40}(event|record)|(event|record).{0,40}(dropped|lost|discarded)|buffer overflow",logtext,re.I):
            notes.append("profiler reports missing activity records")
        if not raw["numeric"]:notes.append("numerical check failed")
        if len(set(raw["actual_pipeline_entries"]))!=1:notes.append("actual dispatch path not uniquely observed")
        if raw.get("host_owned_before_bytes") is None or raw.get("torch_host_owned_peak_bytes") is None:
            notes.append("pinned allocator opening balance or peak unavailable")
        d=max(raw["torch_device_reserved_excluding_params_peak_bytes"],raw["device_excess_before_bytes"]+peak["device"])
        h=max(raw.get("torch_host_owned_peak_bytes") or 0,(raw.get("host_owned_before_bytes") or 0)+peak["pinned"])
        result.update(inside_candidate_memory_events=len(events),trace_peak_new_bytes=peak,
                      conservative_observed_device_bytes=d,conservative_observed_pinned_bytes=h,
                      positive_control_rows=len(ctl),unsupported_api_names=sorted(unsupported))
        if not events:notes.append("no allocation events attributable to the candidate")
        if not notes:
            result["status"]="observed_within_limit" if max(d,h)<=LIMIT else "upper_estimate_exceeds_limit"
        result["reasons"]=sorted(set(notes))
    finally:db.close()
    return result


def runproc(cmd,log,deadline):
    room=deadline-time.time()
    if room<3:return False,"insufficient post-score time"
    with log.open("ab") as f:
        proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        try:rc=proc.wait(timeout=room)
        except subprocess.TimeoutExpired:
            return False,"post-score budget expired"
        finally:
            # nsys starts a collector and a Python worker. Do not orphan a GPU
            # worker when this optional audit runs into the experiment deadline.
            try:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=.4)
                except subprocess.TimeoutExpired:pass
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
            except ProcessLookupError:pass
            proc.wait()
    return rc==0,"exit "+str(rc)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--official",type=Path,required=True);p.add_argument("--cases",type=Path,required=True)
    p.add_argument("--submission",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--grade",type=Path);p.add_argument("--deadline-unix",type=float)
    p.add_argument("--child",action="store_true",help=argparse.SUPPRESS);p.add_argument("--case-id")
    a=p.parse_args()
    if a.child:child(a);return
    def terminate(signum,frame):
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM,terminate)
    if a.grade is None or not a.grade.is_file() or a.deadline_unix is None:
        p.error("--grade (already committed) and --deadline-unix are required")
    official=read(a.grade)
    proof=official["sha256"]["submission_sha256"]
    if digest(a.submission)!=proof:raise ValueError("submission differs from already graded candidate")
    a.output.mkdir(parents=True,exist_ok=True)
    report=a.output/"resource-evidence.json"
    identity=dict(submission_sha256=proof, frozen_grade_sha256=digest(a.grade),cases_sha256=digest(a.cases),
                  method_sha256=digest(__file__),limit_each_bytes=LIMIT,sources=SOURCES)
    prior=read(report) if report.exists() else dict(identity=identity,cases={})
    if prior["identity"]!=identity:raise ValueError("Post-score evidence identity changed")
    nsys=shutil.which("nsys")
    if not nsys:
        prior["availability"]="nsys unavailable; scorer decisions unchanged";save(report,prior);return
    prior["availability"]=nsys
    save(report,prior)
    for case in read(a.cases)["correctness"]:
        if case.get("kind")!="resource" or case["id"] in prior["cases"]:continue
        safe=case["id"]
        if not re.fullmatch(r"[\w.-]+",safe):raise ValueError("invalid fixture ID")
        # Retain old partial reports and use a new attempt if the worker was interrupted.
        dest=a.output/(safe+"-"+str(time.time_ns()))
        dest.mkdir()
        prefix=dest/"trace";raw=dest/"child.json";log=dest/"profile.log";db=dest/"trace.sqlite"
        case_result=dict(case=safe,status="unresolved",attempt=dest.name)
        try:
            cmd=[nsys,"profile","--trace=cuda,nvtx","--sample=none","--cpuctxsw=none","--cuda-memory-usage=true",
                 "-o",str(prefix),sys.executable,str(Path(__file__).resolve()),"--child","--case-id",safe,
                 "--official",str(a.official),"--cases",str(a.cases),"--submission",str(a.submission),"--output",str(raw)]
            ok,why=runproc(cmd,log,a.deadline_unix)
            if not ok:raise RuntimeError("nsys profile "+why)
            reportfile=next((f for f in (prefix.with_suffix(".nsys-rep"),prefix.with_suffix(".qdrep")) if f.exists()),None)
            if reportfile is None:raise RuntimeError("capture missing")
            ok,why=runproc([nsys,"export","--type","sqlite","--output",str(db),str(reportfile)],log,a.deadline_unix)
            if not ok:raise RuntimeError("nsys export "+why)
            case_result.update(analysis(db,read(raw),log.read_text(errors="replace")))
        except (OSError,ValueError,StopIteration,KeyError,sqlite3.DatabaseError,RuntimeError) as exc:
            case_result["error"]=repr(exc)[:480]
        prior["cases"][safe]=case_result;save(report,prior)
        if time.time()>=a.deadline_unix:break


if __name__=="__main__":main()
