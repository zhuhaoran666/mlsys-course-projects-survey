"""Run one already selected policy. Hold-out extra tests live only on a separate grader."""
import collections
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import random
import signal
import subprocess
import sys
import time
import uuid
import zipfile

import agent
import unit


def task_inputs(folder):
    refs = [folder/"task.json", folder/"initial_failure.log"]
    refs += sorted(p for p in (folder/"repo").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    check = hashlib.sha256()
    for p in refs:
        if not p.is_file():
            raise ValueError("Missing visible task artifact: " + str(p))
        check.update(p.relative_to(folder).as_posix().encode() + b"\0")
        check.update(hashlib.sha256(p.read_bytes()).digest())
    return check.hexdigest()


def trees(args):
    root=args.out/"final-input-public"
    with zipfile.ZipFile(args.official) as bundle:
        checker=unit.course_checker(root,bundle)
        for name in bundle.namelist():
            if name.startswith("p02/tasks/") and not (root/name).exists():
                bundle.extract(name,root)
    public={p.name:p for p in sorted((root/"p02/tasks").iterdir()) if (p/"task.json").is_file()}
    held={p.name:p for p in sorted(args.visible.iterdir()) if (p/"task.json").is_file()}
    if len(public)!=16 or len(held)!=48 or set(public)&set(held):
        raise ValueError(f"Final requires 16 public and 48 distinct visible task IDs; found {len(public)} and {len(held)}")
    return public,held,checker


def make_manifest(args, public, held):
    p,h=sorted(public),sorted(held)
    rng=random.Random(20261202)
    rng.shuffle(p);rng.shuffle(h)
    order=[]
    for i in range(16):
        group=[p[i]]+h[3*i:3*i+3]
        rng.shuffle(group);order.extend(group)
    return {"selected_sha256":unit.digest(args.out/"selected.json"),"order":order,
            "inputs":{k:{"split":"public" if k in public else "heldout", "sha256":task_inputs(v)}
                      for k,v in {**public,**held}.items()}}


def run_final(args):
    unit.check_protocol(args.out,args.official,args.model)
    selected=unit.read(args.out/"selected.json")["strategy"]
    if (args.out/"final-seal.json").exists() or (args.out/"final-grade.json").exists():
        raise ValueError("The final outputs have already been sealed")
    if args.independent is not None:
        raise ValueError("Do not mount or supply held-out independent tests to model inference")
    if not (args.out/"final-clock.json").exists():
        unit.save(args.out/"final-clock.json",{"first_launch_unix":time.time(),
                                               "backend":args.backend})
    public,held,checker=trees(args)
    tasks={**public,**held}
    manifest=make_manifest(args,public,held)
    mpath=args.out/"final-manifest.json"
    if mpath.exists() and unit.read(mpath)!=manifest:
        raise ValueError("Visible inputs or selected strategy changed after final began")
    if not mpath.exists(): unit.save(mpath,manifest)
    order=manifest["order"]
    next_ids=[k for k in order if not (args.out/"final"/k/"result.json").exists()]
    if not next_ids:
        print("64 final records already exist",flush=True);return
    journal=args.out/"final-sessions"/(dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    session={"backend":args.backend,"status":"loading","completed":0}
    unit.save(journal,session)
    try:
        generate,env=unit.get_model(args)
        session.update(environment=env,setup_seconds=time.monotonic()-unit.START,status="working")
        unit.save(journal,session)
        cutoff=unit.START+args.max_seconds
        for key in next_ids:
            if session["completed"]>=args.max_units or cutoff-time.monotonic() < 4:
                break
            dest=args.out/"final"/key
            claim=args.out/"final-started"/(key+".json")
            if claim.exists():
                # Former process was interrupted after receipt. Keep its evidence and move forward
                # without giving the final policy a second independent try on the same task.
                record={"id":key,"strategy":selected,"visible_pass":False,"error":"interrupted after task receipt",
                        "seconds":120,"attempts":[],"backend":args.backend}
                unit.save(dest/"result.json",record)
            else:
                attempt=unit.new_attempt(args.out,key,selected)
                unit.save(claim,{"attempt_directory":str(attempt.relative_to(args.out)), "backend":args.backend,
                                 "started_utc":dt.datetime.now(dt.timezone.utc).isoformat()})
                record=agent.solve(checker,tasks[key],attempt,generate,selected,min(120,cutoff-time.monotonic()))
                record["backend"]=args.backend
                unit.finish(attempt,dest,record)
            session["completed"]+=1
            session["elapsed_seconds"]=time.monotonic()-unit.START
            unit.save(journal,session)
            print("final",key,record["visible_pass"],round(record["seconds"],2),flush=True)
        session["status"]="batch-completed"
    finally:
        session["elapsed_seconds"]=time.monotonic()-unit.START
        unit.save(journal,session)


def validate_frozen(checker, task, patch, output, regression, seconds):
    """Use the official checker, with a wall limit covering its entire process tree."""
    start=time.monotonic()
    if seconds<=0:
        return {"passed":False,"validation_seconds":0.0,"grader_status":"budget_exhausted"}
    argv=[sys.executable,str(checker),"--task",str(task),"--patch",str(patch),"--output",str(output),
          "--regression",str(regression)]
    proc=subprocess.Popen(argv,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    try:
        proc.wait(timeout=seconds)
        if proc.returncode or not output.exists():
            result={"passed":False,"grader_status":"checker_error","error":"official checker failed to complete"}
        else:
            result=unit.read(output)
            result["grader_status"]="checked"
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        result={"passed":False,"grader_status":"timeout","error":"independent validation timed out"}
    result["validation_seconds"]=time.monotonic()-start
    unit.save(output,result)
    return result


def candidate_index(out, manifest, allow_missing):
    proposed={}
    for key in manifest["order"]:
        base=out/"final"/key
        path=base/"result.json"
        if not path.is_file():
            if not allow_missing:
                raise ValueError("Some tasks remain unattempted. Use --seal-missing only at final cutoff.")
            proposed[key]=None
        else:
            rec=unit.read(path)
            proposed[key]={"result_sha256":unit.digest(path),
                           "patch_sha256":unit.digest(base/rec["patch"]) if rec.get("visible_pass") else None}
    return proposed


def private_inputs(args, public, held, destination):
    from probes import public_regression
    explicit=os.environ.get("EIGHT_PUBLIC_INDEPENDENT")
    separate=Path(explicit).resolve() if explicit else None
    if separate is not None and (not separate.is_dir() or Path("/tmp").resolve() not in separate.parents):
        raise ValueError("EIGHT_PUBLIC_INDEPENDENT must be a private directory under /tmp on the grader")
    paths={}
    for key in held:
        paths[key]=args.independent/key/"test_independent.py"
    for key in public:
        path=(separate or args.independent)/key/"test_independent.py"
        if not path.is_file() and separate is None:
            path=destination/key/"public_extra.py"
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(public_regression(key))
        paths[key]=path
    absent=[key for key,path in paths.items() if not path.is_file()]
    if absent:
        raise ValueError("Missing grader-only independent tests: "+", ".join(sorted(absent)))
    return paths


def suite_hashes(public,held,tests):
    per_case={key:unit.digest(path) for key,path in tests.items()}
    combined={}
    for name,group in [("public",public),("heldout",held)]:
        lines="".join(f"{per_case[key]}  {key}/test_independent.py\n" for key in sorted(group))
        combined[name]=hashlib.sha256(lines.encode()).hexdigest()
    return per_case,combined


AUTHOR_MANIFESTS={
    "public":"6ed2762e953840bae6097c8a5c5367451f86817920f5b0f1aa4ae4f2725d1ba8",
    "heldout":"99f99684018c111ef9c0161f5a0d491ce2e84765c9cb1375c91ea1d4b7f51bdb",
}


def check_author_manifests(public, held, per_case):
    verified={}
    for group, tasks, env in [("public",public,"EIGHT_PUBLIC_MANIFEST"),("heldout",held,"EIGHT_HELDOUT_MANIFEST")]:
        path=os.environ.get(env)
        if not path and not (group=="public" and os.environ.get("EIGHT_PUBLIC_INDEPENDENT")):
            continue
        entries={f"independent/{key}/test_independent.py":per_case[key] for key in tasks}
        if group=="heldout":
            for key,folder in tasks.items():
                for entry in folder.rglob("*"):
                    if entry.is_file() and "__pycache__" not in entry.parts:
                        rel=entry.relative_to(folder).as_posix()
                        entries[f"tasks/{key}/{rel}"]=unit.digest(entry)
        rebuilt="".join(f"{digest}  {name}\n" for name,digest in sorted(entries.items())).encode()
        checksum=hashlib.sha256(rebuilt).hexdigest()
        if checksum!=AUTHOR_MANIFESTS[group]:
            raise ValueError("Frozen "+group+" evaluator inputs do not match the independent author's manifest")
        if path:
            manifest=Path(path).resolve()
            if Path("/tmp").resolve() not in manifest.parents or manifest.read_bytes()!=rebuilt:
                raise ValueError("Supplied private manifest differs from the validated "+group+" inputs")
        verified[group]=checksum
    return verified


def grade(args):
    if args.independent is None:
        raise ValueError("Supply evaluator-only independent tests")
    sys.path.insert(0,str(args.pilot.resolve()))
    protocol=unit.read(args.out/"protocol.json")
    if unit.digest(args.official)!=protocol["package_sha256"]:
        raise ValueError("Official ZIP differs from the development protocol")
    public,held,checker=trees(args)
    with zipfile.ZipFile(args.official) as bundle:
        if unit.digest(checker)!=hashlib.sha256(bundle.read("p02/check_patch.py")).hexdigest():
            raise ValueError("Official checker differs from the verified ZIP")
    tasks={**public,**held}
    manifest=unit.read(args.out/"final-manifest.json")
    if make_manifest(args,public,held)!=manifest:
        raise ValueError("Grading inputs differ from frozen selection, public tasks or held-out visible trees")
    destination=Path(os.environ.get("EIGHT_PRIVATE_VALIDATION", str(args.out/"final-validation"))).resolve()
    tests=private_inputs(args,public,held,destination)
    per_case,independent_digests=suite_hashes(public,held,tests)
    author_digests=check_author_manifests(public,held,per_case)
    proposed=candidate_index(args.out,manifest,getattr(args,"seal_missing",False))
    sealpath=args.out/"final-seal.json"
    if sealpath.exists() and unit.read(sealpath)!=proposed:
        raise ValueError("Final records changed since seal")
    if not sealpath.exists():
        unit.save(sealpath,proposed)
    evidence={"manifest_sha256":unit.digest(args.out/"final-manifest.json"),"candidates_sha256":unit.digest(sealpath),
              "selection_sha256":unit.digest(args.out/"selected.json"),"checker_sha256":unit.digest(checker),
              "package_sha256":protocol["package_sha256"],"independent_suite_sha256":independent_digests,
              "verified_author_manifest_sha256":author_digests}
    output=args.out/"final-grade.json"
    if output.exists():
        previous=unit.read(output)
        if previous.get("evidence")!=evidence:
            raise ValueError("Re-entry after grading found different frozen inputs or independent tests")
        print(json.dumps(previous["summary"],indent=2))
        return
    # Persist sanitized verdicts independently of worker-local private tests. A CPU worker
    # can resume with the same sealed candidates and test content without re-running cases.
    verdict_root=args.out/"final-verdicts"
    evidence_key=hashlib.sha256(json.dumps(evidence,sort_keys=True).encode()).hexdigest()
    by_split=collections.defaultdict(list)
    for key,bound in proposed.items():
        split=manifest["inputs"][key]["split"]
        receipt=verdict_root/(key+".json")
        binding={"evidence_sha256":evidence_key,"result_sha256":bound["result_sha256"] if bound else None,
                 "patch_sha256":bound["patch_sha256"] if bound else None,"test_sha256":per_case[key]}
        if receipt.exists():
            prior=unit.read(receipt)
            if prior["binding"]!=binding:
                raise ValueError("Stored independent verdict differs from current frozen evidence")
            by_split[split].append(prior["result"])
            continue
        base=args.out/"final"/key
        record=unit.read(base/"result.json") if bound is not None else {}
        status="unattempted" if not record else "visible_failed"
        if record.get("error")=="interrupted after task receipt" or record.get("budget_interrupted"):
            status="incomplete_repair"
        result={"id":key,"attempted":bool(record),"visible_pass":bool(record.get("visible_pass")),
                "passed":False,"gain":0.0,"status":status,"repair_seconds":record.get("seconds"),
                "independent_sha256":per_case[key]}
        if result["visible_pass"]:
            vpath=destination/key/"independent.json"
            vpath.parent.mkdir(parents=True,exist_ok=True)
            task_left=120-record["seconds"]
            session_left=args.max_seconds-(time.monotonic()-unit.START)-1
            confirm=validate_frozen(checker,tasks[key],base/record["patch"],vpath,tests[key],min(task_left,session_left))
            spent=record["seconds"]+confirm["validation_seconds"]
            passed=bool(confirm["passed"] and spent<=120)
            if confirm["grader_status"]=="checker_error":
                final_status="grader_error"
            elif confirm["grader_status"] in ("timeout","budget_exhausted"):
                final_status="grading_cutoff" if session_left<task_left else "task_timeout"
            elif not passed and spent>120:
                final_status="task_timeout"
            else:
                final_status="passed" if passed else "extra_failed"
            result.update(validation_seconds=confirm["validation_seconds"],evaluated_seconds=spent,
                          passed=passed,status=final_status)
            if passed: result["gain"]=max(0,1-spent/120)
        unit.save(receipt,{"binding":binding,"result":result})
        by_split[split].append(result)
    stats={}
    for k,rows in by_split.items():
        stats[k]={"passed":sum(r["passed"] for r in rows),"attempted":sum(r["attempted"] for r in rows),
                  "denominator":len(rows),"mean_gain":sum(r["gain"] for r in rows)/len(rows),
                  "status_counts":dict(collections.Counter(r["status"] for r in rows))}
    p,h=stats["public"],stats["heldout"]
    task_points=15*p["passed"]/16 + 55*h["passed"]/48 + 5*p["mean_gain"] + 15*h["mean_gain"]
    session_seconds=sum(unit.read(f).get("elapsed_seconds",0) for f in (args.out/"final-sessions").glob("*.json"))
    grader_seconds=time.monotonic()-unit.START
    incomplete={"unattempted","incomplete_repair","grader_error","grading_cutoff"}
    completed=h["passed"]>=24 and all(r["status"] not in incomplete for rows in by_split.values() for r in rows)
    clock=args.out/"final-clock.json"
    elapsed=time.time()-unit.read(clock)["first_launch_unix"] if clock.exists() else None
    bonus=10*(1-elapsed/28800) if completed and elapsed is not None and 0<=elapsed<28800 else 0
    summary={"counts":stats,"task_points_90":task_points,"final_session_seconds":session_seconds,
             "grader_seconds":grader_seconds,"frozen_launch_to_grade_wall_seconds":elapsed,
             "complete_for_time_bonus":completed,"time_bonus_if_only_frozen_evaluation_is_charged":bonus,
             "proxy_total_if_only_frozen_evaluation_is_charged":task_points+bonus}
    unit.save(output,{"summary":summary,"cases":dict(by_split),"evidence":evidence})
    print(json.dumps(summary,indent=2))


def run(args):
    if args.mode=="final":run_final(args)
    else:grade(args)
