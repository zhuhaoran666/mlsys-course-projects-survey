"""Build explicitly synthetic development tasks on demand. Only the evaluator sees regressions."""
import hashlib
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
from types import SimpleNamespace

from families import FAMILIES, POLICY_PREFIX, make_input


def stable_seed(name):
    return int.from_bytes(hashlib.sha256(name.encode()).digest()[:8], "big")


def queue():
    # Randomize defect sets inside each difficulty stratum. Interleave families, variant policies
    # and all seven defect counts rather than presenting the easiest bugs first.
    table = {}
    for name, spec in FAMILIES.items():
        sizes = {}
        for k in range(1, 8):
            cases = [(name, i, mask) for i in range(len(spec["policies"])) for mask in itertools.combinations(range(7), k)]
            random.Random(stable_seed(name+str(k))).shuffle(cases)
            sizes[k] = cases
        table[name] = []
        for row in itertools.zip_longest(*sizes.values()):
            table[name].extend(c for c in row if c is not None)
    tasks = []
    for index, row in enumerate(zip(*table.values())):
        if index < 24:
            tasks.append(("official", index, ()))
        tasks.extend(row)
    return tasks


def task_id(case):
    name, i, mask = case
    if name == "official":
        return f"development-{i:03d}"
    digest = hashlib.sha256(repr(case).encode()).hexdigest()[:11]
    return f"{name}-{digest}"


def visible_log(task):
    result = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                            cwd=task/"repo", text=True, capture_output=True, timeout=5)
    if result.returncode == 0 or "FAILED" not in result.stderr:
        raise ValueError("Fixture does not demonstrate its fault")
    (task/"initial_failure.log").write_text(result.stderr)


def program(parts, policy):
    scope = {"read_policy": lambda: policy.copy()}
    exec(parts["rules"], scope)
    main = "\n".join(line for line in parts["main"].splitlines() if not line.startswith("from src.rules import "))
    exec(main, scope)
    return scope["solve"]


def regression(pairs, method):
    head = ("import unittest\nfrom src.entry import solve\n\n"
            f"class Contract(unittest.TestCase):\n    def test_{method}(self):\n")
    return head + "".join(f"        self.assertEqual(solve({x!r}), {y!r})\n" for x, y in pairs)


def build(case, root, bundle):
    name, variant, mask = case
    key = task_id(case)
    if name == "official":
        task = root/"p02/development"/key
        if not task.exists():
            prefix = f"p02/development/{key}/"
            for member in bundle.namelist():
                if member.startswith(prefix) and ("/reference/" not in member or member.endswith("/reference/test_regression.py")):
                    bundle.extract(member, root)
        return SimpleNamespace(path=task, regression=task/"reference/test_regression.py", family=name)
    dest = root/"dev"/key
    hidden = root/"dev-regressions"/(key+".py")
    if hidden.exists():
        return SimpleNamespace(path=dest, regression=hidden, family=name)
    spec = FAMILIES[name]
    policy = spec["policies"][variant]
    clean = {k:spec[k] for k in ("rules", "main")}
    faulty = clean.copy()
    for ix in mask:
        part, old, new = spec["mutations"][ix]
        if faulty[part].count(old) != 1:
            raise ValueError("Overlapping mutation")
        faulty[part] = faulty[part].replace(old, new)
    good, bad = program(clean, policy), program(faulty, policy)
    rng = random.Random(stable_seed(key))
    seen = set()
    wrong, normal = [], []
    for _ in range(1000):
        x = make_input(name, policy, rng)
        identifier = repr(x)
        if identifier in seen:
            continue
        seen.add(identifier)
        expected = good(x)
        bucket = wrong if expected != bad(x) else normal
        bucket.append((x, expected))
        if len(wrong)>=6 and len(normal)>=8:
            break
    if len(wrong)<2:
        raise ValueError("No distinct fault witnesses")
    visible = wrong[:2] + normal[:1]
    private = wrong[2:14] + normal[1:13]
    if not private:
        raise ValueError("Empty withheld checks")
    repo=dest/"repo"
    for folder in ("src","tests","config"):
        (repo/folder).mkdir(parents=True,exist_ok=True)
    src={"src/entry.py":POLICY_PREFIX+faulty["main"], "src/rules.py":faulty["rules"],
         "config/policy.json":json.dumps(policy,indent=2)+"\n"}
    for path, contents in src.items():
        (repo/path).write_text(contents)
    (repo/"src/__init__.py").touch()
    (repo/"tests/test_visible.py").write_text(regression(visible,"visible"))
    (dest/"task.json").write_text(json.dumps({"id":key, "description":spec["description"],
                                             "editable_paths":list(src)}, indent=2))
    visible_log(dest)
    hidden.parent.mkdir(exist_ok=True)
    hidden.write_text(regression(private,"extra"))
    return SimpleNamespace(path=dest, regression=hidden, family=name)
