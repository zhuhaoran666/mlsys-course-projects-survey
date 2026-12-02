"""Seal final candidates before running a disjoint audit. Reuse the loaded CUDA model."""
import argparse
import datetime as dt
import os
from pathlib import Path
import time
from types import SimpleNamespace

import final_eval
import unit


def seal(args):
    marker=args.out/"CANDIDATES_SEALED"
    public,held,_=final_eval.trees(args)
    manifest=final_eval.make_manifest(args,public,held)
    manifest_path=args.out/"final-manifest.json"
    if manifest_path.exists():
        if unit.read(manifest_path)!=manifest:
            raise ValueError("Final manifest differs")
    else:
        unit.save(manifest_path,manifest)
    contents=final_eval.candidate_index(args.out,manifest,True)
    evidence=args.out/"final-seal.json"
    if evidence.exists() and unit.read(evidence)!=contents:
        raise ValueError("Candidate or result hashes differ")
    if not evidence.exists():
        unit.save(evidence,contents)
    hashes={"candidates_sha256":unit.digest(evidence),"manifest_sha256":unit.digest(manifest_path),
            "selection_sha256":unit.digest(args.out/"selected.json")}
    clock=args.out/"final-clock.json"
    hashes["clock_sha256"]=unit.digest(clock) if clock.exists() else None
    if marker.exists():
        previous=unit.read(marker)
        if any(previous.get(k)!=value for k,value in hashes.items()):
            raise ValueError("Existing seal does not match final evidence")
        return
    coverage={}
    for split in ["public","heldout"]:
        ids=[k for k,v in manifest["inputs"].items() if v["split"]==split]
        attempted=[k for k in ids if contents[k] is not None]
        coverage[split]={"attempted":len(attempted),"denominator":len(ids),
                         "missing":[k for k in ids if k not in attempted]}
    unit.save(marker,{**hashes,"coverage":coverage,"sealed_utc":dt.datetime.now(dt.timezone.utc).isoformat()})
    print("CANDIDATES_SEALED",coverage,flush=True)


def args_from_env():
    root=Path.cwd()
    pilot=Path(os.environ["PILOT_BASE"]).resolve()
    return SimpleNamespace(out=root/"state/p2", visible=root/"src/final-visible/p2/tasks",
                           official=pilot/"p02-public.zip",pilot=pilot/"p2/v2",
                           model=Path(os.environ["EIGHT_MODEL"]).resolve(), backend=os.environ["EIGHT_PLATFORM"],
                           max_units=1000000, max_seconds=0, independent=None,
                           seal_missing=True)


def tail_review(args, generate, deadline):
    """Use a short remaining slice to propose regression checks on previously unreviewed dev errors."""
    from run_p2 import time_limit
    root=args.out/"course-cache"
    review_root=args.out/"audit-reviews"
    selected=unit.read(args.out/"selected.json")["strategy"]
    current=None
    try:
        room=deadline-time.time()
        if room<=.02:return
        with time_limit(room):
            # This off-score diagnostic touches only old development cases and their visible evidence.
            for case in unit.development.queue():
                key=unit.development.task_id(case)
                record=args.out/"dev"/key/selected/"result.json"
                current=review_root/(key+".json")
                if current.exists() or not record.is_file() or unit.read(record)["independent_pass"]:
                    continue
                if case[0]=="official":
                    task=root/"p02/development"/key
                else:
                    task=root/"dev"/key
                meta=unit.read(task/"task.json")
                prompt=(unit.agent.context(task,meta)+"\nThe previous attempted repair failed evaluation. Propose one"
                        " additional executable regression assertion for the most important observable boundary."
                        " Reply with only the assertion or a compact Python test.")
                unit.save(current,{"development_id":key,"status":"started","strategy":selected})
                output,n=generate(prompt)
                unit.save(current,{"development_id":key,"status":"completed","strategy":selected,"tokens":n,
                                   "proposed_test":output})
    except TimeoutError:
        # A partial diagnostic never changes the frozen answer or final score.
        return


def assess(args, deadline):
    unit.check_protocol(args.out,args.official,args.model)
    with unit.exclusive(args.out):
        if not (args.out/"selected.json").is_file():unit.select(args.out)
        normal_load=unit.get_model
        cached=[]
        def persistent_load(opts):
            if cached:
                return cached[0][0],{**cached[0][1],"already_loaded_for_final":True}
            # A restarted assessment near cutoff may not have time for a cold load.
            # SIGALRM prevents model staging from silently exceeding the remaining budget.
            from run_p2 import time_limit
            room=min(deadline-time.time(), opts.max_seconds-(time.monotonic()-unit.START))
            if room<=1:raise TimeoutError("No time remains to load a model")
            with time_limit(room):
                cached.append(normal_load(opts))
            return cached[0]
        import sys
        sys.path.insert(0,str(args.pilot))
        unit.get_model=persistent_load
        if not (args.out/"CANDIDATES_SEALED").is_file():
            unit.START=time.monotonic()
            args.max_seconds=max(0,deadline-time.time()-150)
            if args.max_seconds>4 and not (args.out/"final-seal.json").exists():
                try:
                    final_eval.run_final(args)
                except TimeoutError:
                    # A model load timed out. No model responses are fabricated.
                    print("Loading or final generation stopped at its allowed cutoff",flush=True)
            seal(args)
        else:
            seal(args)
        # The CPU checker acquires a different lock and reads only sealed candidates.
        unit.START=time.monotonic()
        args.max_seconds=max(0,deadline-time.time()-1)
        if args.max_seconds>4:
            try:
                unit.run_work(args, is_audit=True)
            except TimeoutError:
                print("Audit stopped during model setup at cutoff",flush=True)
        if cached and args.max_units>=1000000 and time.time()<deadline:
            tail_review(args,cached[0][0],deadline)


def verify_marker(args):
    marker=unit.read(args.out/"CANDIDATES_SEALED")
    files={"candidates_sha256":"final-seal.json","manifest_sha256":"final-manifest.json",
           "selection_sha256":"selected.json"}
    if any(unit.digest(args.out/f)!=marker[key] for key,f in files.items()):
        raise ValueError("Frozen candidate seal verification failed")
    clock=args.out/"final-clock.json"
    if (unit.digest(clock) if clock.exists() else None)!=marker.get("clock_sha256"):
        raise ValueError("Frozen evaluation clock changed after sealing")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["assess","grade"])
    mode=parser.parse_args().mode
    args=args_from_env()
    deadline=float(os.environ["EIGHT_DEADLINE_UNIX"])
    if mode=="assess":
        assess(args,deadline)
    else:
        import tempfile
        if not (args.out/"CANDIDATES_SEALED").is_file():
            raise SystemExit("Candidates have not yet been sealed")
        verify_marker(args)
        args.independent=Path(os.environ["EIGHT_INDEPENDENT"]).resolve()
        if not args.independent.is_dir() or Path("/tmp").resolve() not in args.independent.parents:
            raise ValueError("EIGHT_INDEPENDENT must point to the grader's mounted private /tmp case directory")
        args.max_seconds=max(0,deadline-time.time()-.5)
        # Only aggregate facts/IDs are retained on AFS. Private tests and diagnostic tracebacks
        # stay in temporary CPU-worker storage outside the scope of the candidate and audit.
        with tempfile.TemporaryDirectory(prefix="p2-final-checks-",dir="/tmp") as private:
            os.environ["EIGHT_PRIVATE_VALIDATION"]=private
            with unit.exclusive(args.out,".grader.lock"):
                final_eval.grade(args)
