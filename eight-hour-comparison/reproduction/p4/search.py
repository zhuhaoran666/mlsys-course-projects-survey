"""Resumable measured search and shape-conditioned P4 policy selection."""
import argparse
import fcntl
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import random
import signal
import statistics
import sys
import time

import torch
import operators as op


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def key(w):
    return digest(canonical(w).encode())


def write(path, value):
    scratch = path.with_suffix(path.suffix + ".tmp-" + str(os.getpid()))
    scratch.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    os.replace(scratch, path)


def read(path):
    return json.loads(path.read_text())


def cases(state, platform):
    return sorted((state / "measurements" / platform).glob("*.json"))


def workload(index, platform, used):
    family = ("matrix", "conv", "norm")[index % 3]
    rng = random.Random(int.from_bytes(hashlib.sha256(f"p4-v1/{platform}/{index}".encode()).digest()[:8], "big"))
    split = "validation" if (index // 3) % 5 == 4 else "train"
    dims = [128, 256, 512, 1024]
    for _ in range(3000):
        if family == "conv":
            w = dict(family=family, B=rng.choice([1,2,4,8]), Cin=rng.choice([8,16,32,64]),
                     Cout=rng.choice([8,16,32,64]), H=rng.choice([16,32,64,128]),
                     W=rng.choice([16,32,64,128]), kernel=rng.choice([1,3]))
        else:
            # Uniform allocation across logarithmic size strata, including tile boundaries.
            exponent = rng.randrange(10, 16)
            m = rng.randrange(2**exponent, 2**(exponent+1))
            if rng.random() < .24:
                m = max(1024, min(65536, 2**rng.randrange(10,17) + rng.choice([-3,-1,0,1,3])))
            w = dict(family=family, M=m)
            if family == "matrix":
                w.update(K=rng.choice(dims), N=rng.choice(dims))
            else:
                w.update(D=rng.choice(dims))
        h = key(w)
        bucket = int(h,16)%10
        if h not in used and (bucket < 8 if split == "train" else bucket == 8):
            return w, split
    return None, split


def compare(actual, expected):
    if actual.shape != expected.shape or actual.dtype != expected.dtype:
        return False
    a, b = actual.reshape(-1), expected.reshape(-1)
    err2 = ref2 = maxerr = 0.
    for i in range(0, a.numel(), 1048576):
        ref = b[i:i+1048576].float()
        delta = (a[i:i+1048576].float()-ref).abs()
        if not bool((delta <= .02 + .02*ref.abs()).all()):
            return False
        err2 += float(delta.square().sum(dtype=torch.float64))
        ref2 += float(ref.square().sum(dtype=torch.float64))
        maxerr = max(maxerr, float(delta.max()))
    return math.sqrt(err2/ref2) <= .02 if ref2 else maxerr <= .02


def timed(name, w, x, params, expected):
    # One warm call checks the actual completed CPU output, then time three complete calls.
    torch.cuda.synchronize()
    before = torch.cuda.memory_allocated()
    torch.cuda.reset_peak_memory_stats()
    seen = op.pipeline(name,w,x,params)
    correct = compare(seen, expected)
    del seen
    if not correct:
        return dict(passed=False, reason="output")
    torch.cuda.synchronize()
    start = time.perf_counter()
    for _ in range(3):
        op.pipeline(name,w,x,params)
    torch.cuda.synchronize()
    seconds = (time.perf_counter()-start)/3
    peak = torch.cuda.max_memory_allocated()-before
    return dict(passed=peak<=512*2**20, seconds=seconds, device_peak_bytes=peak)


def measure(path, obj, reference):
    w = obj["workload"]
    x, params = reference.make_inputs(dict(workload=w,seed=obj["seed"]), "cuda:0")
    if w["family"] == "norm":
        generator = torch.Generator().manual_seed(obj["seed"] + 73)
        for field, offset in (("weight",.5), ("bias",-.5)):
            params[field].copy_(torch.rand(params[field].shape, generator=generator) + offset)
    expected = reference.run_pipeline(w,x,params)
    names = op.choices(w)
    for repetition in range(2):
        sampled = names.copy()
        random.Random(obj["seed"]+repetition).shuffle(sampled)
        for name in sampled:
            option = obj["samples"].setdefault(name, [])
            if len(option)>repetition:
                continue
            try:
                row = timed(name,w,x,params,expected)
            except (RuntimeError, ValueError, TypeError, AssertionError, AttributeError) as exc:
                row = dict(passed=False,error=repr(exc)[:1500])
                torch.cuda.empty_cache()
            option.append(row)
            write(path,obj)
    obj["finished"] = True
    write(path,obj)


def records(state, platform=None):
    paths = sorted((state / "measurements").glob((platform or "*")+"/*.json"))
    return [row for path in paths if (row:=read(path))["finished"] and not row.get("skipped")]


class EndSlot(Exception):
    pass


def run(args):
    origin = time.monotonic()
    state = args.state
    out = state / "measurements" / args.platform
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(args.official.resolve()))
    import reference
    op.reference_pipeline = reference.run_pipeline
    op.strict_precision()
    if "5090" not in torch.cuda.get_device_name(0):
        raise ValueError("Expected a 5090 GPU; got "+torch.cuda.get_device_name(0))
    ref_source = inspect.getsource(reference.run_pipeline)
    ref_file = state/"reference.py.txt"
    if not ref_file.exists():
        ref_file.write_text(ref_source)
    if ref_file.read_text() != ref_source:
        raise RuntimeError("Reference mismatch")
    code_sha = digest(Path(op.__file__).read_bytes()+Path(__file__).read_bytes())
    meta = state/("protocol-"+args.platform+".json")
    protocol = dict(code_sha256=code_sha, reference_sha256=digest(ref_source.encode()),
                    gpu=torch.cuda.get_device_name(),torch=str(torch.__version__), cuda=torch.version.cuda,
                    omp_threads=torch.get_num_threads(),split="SHA256 modulo 10; 0..7 train, 8 validation, 9 excluded")
    if meta.exists() and read(meta)!=protocol:
        raise RuntimeError("Platform protocol differs from existing observations; choose a new state/platform")
    write(meta,protocol)
    started = time.strftime("%Y%m%d-%H%M%S")+"-"+str(os.getpid())
    ledger = state/("session-"+args.platform+"-"+started+".json")
    session = dict(platform=args.platform, planned_seconds=args.seconds, started_unix=time.time(), units_completed=0)
    write(ledger,session)
    lock=(out/".run.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
    known = read(args.official/"cases.json")
    used = {key(row["workload"]) for row in known["correctness"]+known["performance"]}
    if args.exclude_digests:
        used.update(s.strip() for s in args.exclude_digests.read_text().splitlines() if s.strip())
    existing = [read(path) for path in cases(state,args.platform)]
    used.update(key(r["workload"]) for r in existing if r.get("workload"))
    def stopped(signum,frame):
        raise EndSlot()
    signal.signal(signal.SIGTERM,stopped)
    signal.signal(signal.SIGALRM,stopped)
    signal.setitimer(signal.ITIMER_REAL,max(.1,args.seconds-(time.monotonic()-origin)))
    index=0
    try:
        while args.units is None or session["units_completed"] < args.units:
            path = out/f"{index:07d}.json"
            if path.exists():
                obj = read(path)
                if obj["finished"]:
                    index+=1
                    continue
            else:
                w, split = workload(index,args.platform,used)
                obj = dict(index=index, split=split, workload=w, seed=560173+index*19,
                           platform=args.platform,samples={},finished=False)
                if w is None:
                    obj.update(finished=True, skipped="finite shape region exhausted")
                    write(path,obj); index+=1
                    continue
                used.add(key(w))
            measure(path,obj,reference)
            session["units_completed"]+=1
            session["elapsed_seconds"]=time.monotonic()-origin
            session["last_unit"]=index
            write(ledger,session)
            if session["units_completed"]==1 or session["units_completed"]%10==0:
                print("P4",args.platform,session["units_completed"],"complete units;",round(session["elapsed_seconds"],1),"s",flush=True)
            index+=1
    except EndSlot:
        session["end_reason"]="budget or termination signal"
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        session.update(elapsed_seconds=time.monotonic()-origin,ended_unix=time.time())
        write(ledger,session)


def scores(obj):
    baseline = obj["samples"]["reference"]
    if not all(r.get("passed") and r.get("seconds",0)>0 for r in baseline):
        return {}
    base = statistics.median(s["seconds"] for s in baseline)
    result={}
    for name, samples in obj["samples"].items():
        if len(samples)==2 and all(s.get("passed") and s.get("seconds",0)>0 for s in samples):
            raw = math.log2(base/statistics.median(s["seconds"] for s in samples))
            result[name] = min(1.,max(0.,raw)) + .015*max(-2.,min(3.,raw))
        else:
            result[name] = None
    return result


def freeze(args):
    data = records(args.state,args.platform)
    tuning = [r for r in data if r["split"]=="train"]
    check = [r for r in data if r["split"]=="validation"]
    policy = dict(ranking={},neighbors={},examples={})
    model_report={}
    for family in ("matrix","conv","norm"):
        rows=[r for r in tuning if r["workload"]["family"]==family]
        values=[(op.shape_features(r["workload"]),scores(r)) for r in rows]
        values=[(f,s) for f,s in values if s]
        options={n for f,s in values for n in s} | {"reference"}
        allowed={}
        for name in options:
            available=[s[name] for f,s in values if name in s]
            if available and None not in available:
                allowed[name]=statistics.mean(available)
        allowed.setdefault("reference",0.)
        policy["ranking"][family]=sorted(allowed,key=lambda n:(-allowed[n],n))
        policy["examples"][family]=[(f,{n:v for n,v in s.items() if n in allowed and v is not None}) for f,s in values]
        validation=[(r["workload"], scores(r)) for r in check if r["workload"]["family"]==family]
        averages={}
        for k in (0,5,15,35):
            policy["neighbors"][family]=k
            observed=[s.get(op.select(policy,w)) for w,s in validation if s]
            averages[k]=statistics.mean(x if x is not None else 0 for x in observed) if observed else 0.
        best=max(averages,key=averages.get)
        policy["neighbors"][family]=best
        model_report[family]=dict(train=len(values),validation=len(validation), validation_scores=averages, neighbors=best,
                                  ranking=policy["ranking"][family])
    source = Path(op.__file__).read_text()
    baseline = (args.state/"reference.py.txt").read_text().replace("def run_pipeline(","def reference_pipeline(",1)
    output = source+"\n"+baseline+"\nPOLICY="+repr(policy)+"\nstrict_precision()\n\n"
    output += "@functools.lru_cache(maxsize=512)\ndef _choose(shape):\n    return select(POLICY, dict(shape))\n\n"
    output += "def run_pipeline(workload, inputs_cpu, params_device):\n    variant = _choose(tuple(sorted(workload.items())))\n    return pipeline(variant, workload, inputs_cpu, params_device)\n"
    args.output.parent.mkdir(parents=True,exist_ok=True)
    if args.output.exists():
        raise FileExistsError("Frozen submissions are immutable: "+str(args.output))
    args.output.write_text(output)
    write(args.output.with_suffix(".selection.json"),dict(policy_summary=model_report,sha256=digest(output.encode()), completed_units=len(data)))
    print(json.dumps(model_report),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    a=sub.add_parser("run")
    a.add_argument("--official",type=Path,required=True)
    a.add_argument("--state",type=Path,required=True)
    a.add_argument("--platform",required=True)
    a.add_argument("--seconds",type=float,required=True)
    a.add_argument("--units",type=int)
    a.add_argument("--exclude-digests",type=Path)
    f=sub.add_parser("freeze")
    f.add_argument("--state",type=Path,required=True)
    f.add_argument("--output",type=Path,required=True)
    f.add_argument("--platform")
    args=parser.parse_args()
    with torch.inference_mode():
        if args.action=="run": run(args)
        else: freeze(args)


if __name__ == "__main__":
    main()
