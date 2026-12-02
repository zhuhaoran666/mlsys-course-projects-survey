"""Run the frozen per-file repair agent on three independently authored repos."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from file_mode import repair_files
from run_p2 import dump, load_model, verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((ROOT / "manifest.json").read_text())
    for name, digest in manifest["inputs"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Holdout changed: {name}")
    for name, digest in manifest["agent"].items():
        if hashlib.sha256((ROOT.parent / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Agent differs from frozen v2: {name}")
    begin = time.monotonic()
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        with zipfile.ZipFile(args.package) as bundle:
            checker = Path(bundle.extract("p02/check_patch.py", tmp))
        tasks = []
        for name in ("render", "inventory", "billing"):
            task = tmp / name
            shutil.copytree(ROOT / name, task, ignore=shutil.ignore_patterns("__pycache__"))
            failure = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                                     cwd=task / "repo", capture_output=True, text=True)
            if not failure.returncode or "AssertionError" not in failure.stderr:
                raise RuntimeError("Expected visible failure missing: " + name)
            (task / "initial_failure.log").write_text(failure.stderr)
            tasks.append(task)
        generate, environment = load_model(args.model)
        environment["setup_seconds"] = time.monotonic() - begin
        dump(args.output / "environment.json", environment)
        records = []
        for task in tasks:
            rec = repair_files(checker, task, args.output / task.name, generate)
            records.append(rec)
            print(task.name, rec["visible_pass"], round(rec["seconds"], 2), flush=True)
        # All attempts for all three cases are frozen before any blind check.
        for task, rec in zip(tasks, records):
            rec["independent_pass"] = False
            if rec["visible_pass"]:
                where = args.output / task.name
                result = verify(checker, task, where / rec["patch"], where / "independent.json",
                                ROOT / "regression" / (task.name + ".py"))
                rec["independent_pass"] = result["passed"]
        dump(args.output / "summary.json", dict(elapsed_seconds=time.monotonic()-begin, tasks=records))


if __name__ == "__main__":
    main()
