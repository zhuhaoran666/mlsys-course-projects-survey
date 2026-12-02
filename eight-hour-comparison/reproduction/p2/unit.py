"""Resumable P2 development, development-only strategy selection, single final and audits."""
import argparse
import collections
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import uuid
import zipfile

import agent
import development

START = time.monotonic()


def read(path):
    return json.loads(path.read_text())


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp=path.with_name("." + path.name + "-" + uuid.uuid4().hex[:8])
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False)+"\n")
    os.replace(tmp,path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextlib.contextmanager
def exclusive(out, name=".writer.lock"):
    out.mkdir(parents=True, exist_ok=True)
    with (out/name).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def check_protocol(out, package, model):
    module=Path(__file__).resolve().parent
    values={"protocol":"p2-8h-v1","strategies":list(agent.STRATEGIES),"model_revision":Path(model).name,
            "package_sha256":digest(package),"candidate_sha256":digest(module/"agent.py"),
            "families_sha256":digest(module/"families.py"),"fixtures_sha256":digest(module/"development.py")}
    path=out/"protocol.json"
    if path.exists() and read(path)!=values:
        raise ValueError("Previous protocol disagrees with the supplied model, corpus or repair policy")
    if not path.exists():
        save(path,values)


def get_model(args):
    sys.path.insert(0,str(args.pilot.resolve()))
    # Frozen HF model and greedy-decoding function shared with the short trial.
    import low_ram
    return low_ram.load_model(str(args.model))


def course_checker(root, bundle):
    file=root/"p02/check_patch.py"
    if not file.exists():
        bundle.extract("p02/check_patch.py",root)
    return file


def schedule():
    for i, case in enumerate(development.queue()):
        k=i%len(agent.STRATEGIES)
        for method in agent.STRATEGIES[k:]+agent.STRATEGIES[:k]:
            yield case, method


def new_attempt(base,id,strategy):
    folder = base/"in-progress"/(id+"--"+strategy+"--"+uuid.uuid4().hex[:8])
    folder.parent.mkdir(parents=True, exist_ok=True)
    return folder


def finish(attempt,dest,record):
    save(attempt/"result.json",record)
    dest.parent.mkdir(parents=True,exist_ok=True)
    os.rename(attempt,dest)


def checked_dev(args, samples, root, bundle, checker, generate, deadline, area):
    from run_p2 import verify
    complete = 0
    for case, method in samples:
        key=development.task_id(case)
        dest=args.out/area/key/method
        if (dest/"result.json").exists():
            continue
        if complete >= args.max_units or deadline-time.monotonic()<4:
            break
        if (args.out/"fixture-skips"/(key+".json")).exists():
            continue
        try:
            task=development.build(case,root,bundle)
        except ValueError as exc:
            skip=args.out/"fixture-skips"/(key+".json")
            if not skip.exists():
                save(skip,{"id":key,"reason":str(exc)})
            continue
        remaining=deadline-time.monotonic()-2
        if remaining < 2:
            break
        attempt=new_attempt(args.out,key,method)
        result=agent.solve(checker,task.path,attempt,generate,method,min(120,remaining))
        result["family"]=task.family
        result["backend"]=args.backend
        if result.get("budget_interrupted"):
            break
        result["independent_pass"]=False
        if result["visible_pass"]:
            checked=verify(checker,task.path,attempt/result["patch"],attempt/"extra.json",task.regression)
            result["independent_pass"]=checked["passed"]
        finish(attempt,dest,result)
        complete+=1
        print(area,key,method,result["independent_pass"],round(result["seconds"],2),flush=True)
    return complete


def run_work(args, is_audit=False):
    check_protocol(args.out,args.official,args.model)
    which="audit" if is_audit else "dev"
    if is_audit:
        if not (args.out/"CANDIDATES_SEALED").exists():
            raise ValueError("Audits require the irreversible candidate seal")
        selected=read(args.out/"selected.json")["strategy"]
        # A deterministic unused tail from the task order, excluding any case used for method selection.
        samples=((case,selected) for case in reversed(development.queue())
                 if not (args.out/"dev"/development.task_id(case)).exists())
    else:
        if (args.out/"selected.json").exists():
            raise ValueError("Development policy selection has already been frozen")
        samples=schedule()
    journal=args.out/"sessions"/(dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    session={"mode":which,"backend":args.backend,"status":"loading","budget_seconds":args.max_seconds}
    save(journal,session)
    try:
        generate,env=get_model(args)
        session.update(status="working",environment=env,setup_seconds=time.monotonic()-START)
        save(journal,session)
        root=args.out/"course-cache"
        with zipfile.ZipFile(args.official) as bundle:
            checker=course_checker(root,bundle)
            session["completed_units"]=checked_dev(args,samples,root,bundle,checker,generate,
                                                    START+args.max_seconds,which)
        session["status"]="completed"
    finally:
        session["elapsed_seconds"]=time.monotonic()-START
        save(journal,session)


def select(out):
    path=out/"selected.json"
    if path.exists():
        print(json.dumps(read(path),ensure_ascii=False));return
    cohorts=collections.defaultdict(list)
    for case_dir in sorted((out/"dev").iterdir()):
        files=[case_dir/m/"result.json" for m in agent.STRATEGIES]
        if all(f.exists() for f in files):
            rows=[read(f) for f in files]
            cohorts[rows[0]["family"]].append(rows)
    if not cohorts:
        raise ValueError("No complete paired development cohort")
    table=[]
    for j,m in enumerate(agent.STRATEGIES):
        fractions=[];rates=[];times=[]
        for family, rows in cohorts.items():
            group=[paired[j] for paired in rows]
            fractions.append(sum(x["independent_pass"] for x in group)/len(group))
            rates.append(sum((1-x["seconds"]/120) if x["independent_pass"] else 0 for x in group)/len(group))
            times.append(sum(x["seconds"] for x in group)/len(group))
        table.append(dict(strategy=m, pass_macro=sum(fractions)/len(fractions),
                          speed_gain_macro=sum(rates)/len(rates), seconds_macro=sum(times)/len(times)))
    best=max(table,key=lambda r:(r["pass_macro"],r["speed_gain_macro"],-r["seconds_macro"]))
    result={"strategy":best["strategy"],"paired_families":{k:len(v) for k,v in cohorts.items()},"ranking":table,
            "protocol_sha256":digest(out/"protocol.json"),"selected_utc":dt.datetime.now(dt.timezone.utc).isoformat()}
    save(path,result)
    print(json.dumps(result,indent=2))


def arguments():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["work","audit","select","final","grade"])
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--official",type=Path)
    p.add_argument("--pilot",type=Path)
    p.add_argument("--model",type=Path)
    p.add_argument("--backend",default="unspecified")
    p.add_argument("--max-seconds",type=float,default=1200)
    p.add_argument("--max-units",type=int,default=100000)
    p.add_argument("--visible",type=Path)
    p.add_argument("--independent",type=Path)
    p.add_argument("--seal-missing",action="store_true")
    return p.parse_args()


if __name__=="__main__":
    args=arguments()
    args.out=args.out.resolve()
    with exclusive(args.out, ".grader.lock" if args.mode=="grade" else ".writer.lock"):
        if args.mode=="select":
            select(args.out)
        elif args.mode in ("final","grade"):
            import final_eval
            final_eval.run(args)
        else:
            run_work(args,args.mode=="audit")
