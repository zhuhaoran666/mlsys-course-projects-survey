import hashlib, json, math, statistics
from pathlib import Path

def doc(path):
    return json.loads(path.read_text())

def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def require(test, message):
    if not test:
        raise ValueError(message)

def simple_path(name):
    p=Path(name)
    require(name and not p.is_absolute() and all(s not in (".","..","") for s in name.split("/")) and "\\" not in name, "Unsafe member")
    return p

def verify_public(root):
    """Recalculate primary scores from the public per-case outcomes and measured round times."""
    index=doc(root/"SHA256.json")
    for name,want in index.items():
        require(hashfile(root/simple_path(name))==want, "Modified artifact "+name)
    rows=doc(root/"measurements.json")
    scores={}
    p2_total=0
    for split,correct_weight,time_weight,num in (("public",15,5,16),("heldout",55,15,48)):
        cases=rows["p2"]["splits"][split]["cases"]
        require(len(cases)==num and len(set(r["id"] for r in cases))==num,"Incorrect P2 cohort")
        gains=[];passed=0
        for r in cases:
            t=r["evaluated_seconds"]
            ok=r["status"]=="passed" and t is not None and 0<=t<=120
            require(ok==bool(r["passed"]),"Mismatched P2 verdict "+r["id"])
            passed+=ok;gains.append(1-t/120 if ok else 0.)
        p2_total+=correct_weight*passed/num+time_weight*statistics.mean(gains)
    scores["p2_task_points_90"]=p2_total
    strict=conditional=0.
    resource={k:v["primary_passed"] for k,v in rows["p4"]["resources"].items()}
    for split,cw,w,num in (("public",10,.25,9),("heldout",30,.75,24)):
        domain=rows["p4"]["splits"][split]
        tests=domain["correctness"]
        require(len(tests)==num,"Incorrect P4 cohort")
        strict+=cw*sum(r["passed"] is True for r in tests)/num
        conditional+=cw*sum(r["passed"] is True or (r["kind"]=="resource" and r["passed"] is None) for r in tests)/num
        gains={k:[] for k in ("matrix","norm","conv")}
        for r in domain["performance"]:
            require(r["timing_provenance"]=="one_gpu_host_and_scorer" and r["status"]=="passed","Unverified P4 timing")
            a,b=r["baseline_round_seconds"],r["candidate_round_seconds"]
            require(len(a)==len(b)==3 and min(a+b)>0,"Incomplete performance timing")
            ratio=statistics.median(a)/statistics.median(b)
            gains[r["family"]].append(min(1,max(0,math.log2(ratio))))
        require(all(len(v)==(1 if split=="public" else 2) for v in gains.values()),"Wrong family weights")
        for k,g in gains.items():
            unit=50*w*statistics.mean(g)/3
            if resource[k] is True:strict+=unit
            if resource[k] is not False:conditional+=unit
    scores.update(p4_strict_task_points_90=strict,p4_conditional_task_points_90=conditional)
    expected={"p2_task_points_90":rows["p2"]["scores"]["strict_task_points_90"],
              "p4_strict_task_points_90":rows["p4"]["scores"]["strict_task_points_90"],
              "p4_conditional_task_points_90":rows["p4"]["scores"]["conditional_if_unknown_resources_pass"]}
    require(all(math.isclose(v,expected[k],abs_tol=1e-8,rel_tol=0) for k,v in scores.items()), "Score mismatch")
    return scores

if __name__=="__main__":
    print(json.dumps(verify_public(Path(__file__).resolve().parent), indent=2))
