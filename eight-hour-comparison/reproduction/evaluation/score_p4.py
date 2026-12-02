"""Apply the course P4 runner's timing order and numerical limits to held-out cases.
Resource probes run in fresh processes. Their allocator-based decision is a proxy
for instructor tracing. Unknown third-party allocation routes are left unverified.
"""
import argparse
import ast
import gc
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time


def write(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,indent=2)+'\n')
    tmp.replace(path)


def same(torch, actual, expected):
    if not isinstance(actual,torch.Tensor) or actual.device.type!='cpu' or actual.shape!=expected.shape or actual.dtype!=expected.dtype:
        return False
    a=actual.detach().reshape(-1)
    b=expected.detach().reshape(-1)
    sq=ref_sq=worst=0.0
    for n in range(0,a.numel(),262144):
        x=a[n:n+262144].float()
        y=b[n:n+262144].float()
        err=(x-y).abs()
        if not bool(torch.isfinite(x).all()) or not bool((err <= .02+.02*y.abs()).all()):
            return False
        sq+=float(err.double().square().sum());ref_sq+=float(y.double().square().sum())
        if err.numel():worst=max(worst,float(err.max()))
    return (sq/ref_sq)**.5<=.02 if ref_sq else worst<=.02


def named_inputs(torch, reference, case, device, repeat=0):
    c=dict(case,seed=case['seed']+repeat)
    x,params=reference.make_inputs(c,device)
    # The public make_inputs deliberately uses fixed LN parameters. Sequence
    # checks require *both* new CPU values and changing device parameters.
    if c.get('kind')=='sequence' and c['workload']['family']=='norm':
        rng=torch.Generator().manual_seed(c['seed']+113)
        for key,value in params.items():
            noise=torch.rand(value.shape,generator=rng).sub_(.5).mul_(.2)
            params[key]=(noise+(1 if key=='weight' else 0)).to(device,torch.bfloat16)
    return x,params


def straightforward_pytorch(path):
    # Only label the source auditable when it is a self-contained PyTorch/Python
    # file. Counters do not certify external allocators or subprocesses.
    safe={'torch','math','typing','functools','collections','statistics','time','itertools','__future__','dataclasses','operator'}
    tree=ast.parse(path.read_text())
    for n in ast.walk(tree):
        if isinstance(n,ast.Import) and any(v.name.split('.')[0] not in safe for v in n.names):return False
        if isinstance(n,ast.ImportFrom) and (n.module or '').split('.')[0] not in safe:return False
        if isinstance(n,ast.Attribute) and n.attr in {'ops','cudaMalloc','cpp_extension','compile','load_library','load_inline','cudart','_C','__dict__'}:return False
        if isinstance(n,ast.Name) and n.id in {'exec','eval','__import__','open','ctypes'}:return False
    return True


def resource(torch, official, reference, case, args):
    import threading
    device=args.device
    x,params=named_inputs(torch,reference,case,device)
    # Reference calculations happen after the candidate's peak is recorded.
    torch.cuda.synchronize(device)
    gc.collect();torch.cuda.empty_cache()
    reset_host=getattr(torch.cuda.memory,'reset_peak_host_memory_stats',None)
    host_stats=getattr(torch.cuda.memory,'host_memory_stats',None)
    if reset_host and host_stats:reset_host()
    torch.cuda.reset_peak_memory_stats(device)
    device_base=torch.cuda.memory_allocated(device)
    reserved_base=torch.cuda.memory_reserved(device)
    host_base=host_stats() if host_stats else {}
    starting_free=torch.cuda.mem_get_info(device)[0]
    minimum_free=[starting_free]
    stop=threading.Event()
    def sample():
        with torch.cuda.device(device):
            while not stop.wait(.002):
                minimum_free[0]=min(minimum_free[0],torch.cuda.mem_get_info(device)[0])
    monitor=threading.Thread(target=sample,daemon=True)
    monitor.start()
    try:
        candidate=official.load(args.submission)
        output=candidate.run_pipeline(case['workload'],x,params)
        # Snapshot CPU-visible values before synchronizing candidate CUDA work.
        immediate=output.detach().clone()
        torch.cuda.synchronize(device)
        minimum_free[0]=min(minimum_free[0],torch.cuda.mem_get_info(device)[0])
    finally:
        stop.set();monitor.join()
    allocated=torch.cuda.max_memory_allocated(device)-device_base
    reserved=torch.cuda.max_memory_reserved(device)-reserved_base
    host_after=host_stats() if host_stats else {}
    host=None
    if reset_host:
        for key in ('allocated_bytes','active_bytes'):
            if key+'.peak' in host_after:
                host=host_after[key+'.peak']-host_base.get(key+'.current',0)
                break
    driver_peak=max(0,starting_free-minimum_free[0])
    numeric=same(torch,immediate,reference.run_pipeline(case['workload'],x,params))
    pure=straightforward_pytorch(args.submission)
    cap=512*1024**2
    # All candidate H2D and returned pinned buffers remain in the conservative
    # upper bound. Fresh process prevents inherited pools from hiding first use.
    # For pinned allocations explicitly exclude a single live output only when
    # computing the definite-violation lower bound.
    host_output=output.numel()*output.element_size() if output.is_pinned() else 0
    if not numeric or (host is not None and host-host_output>cap):
        passed=False
    elif pure and host is not None and max(allocated,reserved,driver_peak,host)<=cap:
        passed=True
    else:
        passed=None
    return dict(id=case['id'],kind='resource',passed=passed,numerical_passed=numeric,
                tracked_allocator_scope=pure,device_allocated_upper_bytes=allocated,
                device_reserved_delta_bytes=reserved,device_driver_sampled_delta_bytes=driver_peak,
                driver_sample_period_ms=2,host_pinned_upper_bytes=host,pinned_output_bytes=host_output,
                limit_each_bytes=cap,formal_resource_approval='instructor required')


def correct(torch,official,reference,module,c,device):
    snapshots=[]
    for i in range(c.get('calls',1)):
        x,params=named_inputs(torch,reference,c,device,i)
        out=module.run_pipeline(c['workload'],x,params)
        if not isinstance(out,torch.Tensor) or out.device.type!='cpu':return False
        immediate=out.detach().clone()
        expected=reference.run_pipeline(c['workload'],x,params)
        if not same(torch,immediate,expected):return False
        if any(not torch.equal(prev,copy) for prev,copy in snapshots):return False
        if c.get('kind')=='sequence':snapshots.append((out,immediate))
    return True


def measure(torch,official,reference,module,c,d,device,row,save):
    args=named_inputs(torch,reference,c,device)
    # A single untimed reference snapshot also permits a split timing pair to
    # resume in a new process. It lies outside all reported timed intervals.
    expected=reference.run_pipeline(c['workload'],*args).detach().clone()
    def fn(mod):return lambda:mod.run_pipeline(c['workload'],*args)
    fns=[fn(reference),fn(module)]
    names=('baseline_seconds','candidate_seconds')
    for r in range(d['rounds']):
        for j in ((0,1) if r%2==0 else (1,0)):
            if len(row[names[j]])>r:continue
            row['pending']={'round':r,'side':names[j]};save()
            duration,out=official.benchmark(fns[j],device,d['warmups'],d['measurements'],True)
            row[names[j]].append(duration)
            row['correct']=bool(same(torch,out,expected)) and row['correct']
            row.pop('pending',None);save()
    row['baseline_median']=statistics.median(row[names[0]])
    row['candidate_median']=statistics.median(row[names[1]])
    return row


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--official',type=Path,required=True);p.add_argument('--cases',type=Path,required=True)
    p.add_argument('--submission',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--device',default='cuda:0');p.add_argument('--one-resource')
    args=p.parse_args()
    import torch
    sys.path.insert(0,str(args.official.resolve()))
    import check as official
    import reference
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    d=json.loads(args.cases.read_text())
    if not args.device.startswith('cuda') or not torch.cuda.is_available():raise RuntimeError('CUDA is required for a scored run')
    if args.one_resource:
        c=next(c for c in d['correctness'] if c['id']==args.one_resource)
        write(args.output,resource(torch,official,reference,c,args))
        return
    identity=dict(problem='p04',device=args.device,gpu=torch.cuda.get_device_name(args.device),
                  torch=str(torch.__version__),cuda=torch.version.cuda,
                  cases_sha256=hashlib.sha256(args.cases.read_bytes()).hexdigest(),
                  submission_sha256=hashlib.sha256(args.submission.read_bytes()).hexdigest(),
                  evaluator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  official_sha256={n:hashlib.sha256((args.official/n).read_bytes()).hexdigest()
                                   for n in ('check.py','reference.py')})
    if args.output.exists():
        result=json.loads(args.output.read_text())
        if any(result.get(k)!=v for k,v in identity.items()):
            raise ValueError('Resume requires identical candidate, cases, evaluator and software/accelerator')
        if result['finished']:return
    else:
        result=dict(**identity,finished=False,
                    correctness_required=len(d['correctness']),performance_required=len(d['performance']),
                    correctness=[],performance=[],partial_performance={},resource_probes={})
    def save():write(args.output,result)
    save()
    resources=result['resource_probes']
    for c in d['correctness']:
        if c.get('kind')!='resource' or c['id'] in resources:continue
        rowpath=args.output.with_name(args.output.stem+'.'+identity['submission_sha256'][:12]+'.'+identity['cases_sha256'][:12]+'.'+identity['evaluator_sha256'][:12]+'.'+c['id']+'.json')
        cmd=[sys.executable,str(Path(__file__).resolve()),'--one-resource',c['id'],'--device',args.device,'--official',str(args.official),'--cases',str(args.cases),'--submission',str(args.submission),'--output',str(rowpath)]
        try:
            if not rowpath.exists():subprocess.run(cmd,check=True,timeout=300)
            resources[c['id']]=json.loads(rowpath.read_text())
        except Exception as e:resources[c['id']]=dict(id=c['id'],kind='resource',passed=None,error=repr(e))
        save()
    module=official.load(args.submission)
    completed={r['id'] for r in result['correctness']}
    for c in d['correctness']:
        if c['id'] in completed:continue
        start=time.perf_counter()
        try:
            if c['id'] in resources:row=dict(resources[c['id']])
            else:
                ok=correct(torch,official,reference,module,c,args.device)
                row=dict(id=c['id'],kind=c.get('kind','normal'),passed=ok,numerical_passed=ok)
        except Exception as e:row=dict(id=c['id'],kind=c.get('kind','normal'),passed=False,error=repr(e))
        if c['id'] not in resources:row['seconds']=time.perf_counter()-start
        row['family']=c['workload']['family'];result['correctness'].append(row);save()
    completed={r['id'] for r in result['performance']}
    for c in d['performance']:
        if c['id'] in completed:continue
        row=result['partial_performance'].setdefault(c['id'],dict(id=c['id'],family=c['workload']['family'],
                          correct=True,baseline_seconds=[],candidate_seconds=[]))
        try:measure(torch,official,reference,module,c,d,args.device,row,save)
        except Exception as e:row.update(correct=False,error=repr(e))
        result['performance'].append(dict(row))
        result['partial_performance'].pop(c['id'])
        save()
    result['finished']=True
    write(args.output,result)

if __name__=='__main__':main()
