"""Inspect the released P02 ZIP without importing or executing its contents.

Usage: python3 p02_split.py /path/to/p02-public.zip
"""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile


def read_tasks(archive):
    tasks = []
    for entry in json.loads(archive.read("p02/tasks.json")):
        base = "p02/" + entry["path"]
        meta = json.loads(archive.read(f"{base}/task.json"))
        editable = tuple(archive.read(f"{base}/repo/{p}") for p in meta["editable_paths"])
        tests = archive.read(f"{base}/repo/tests/test_behavior.py").decode()
        log = archive.read(f"{base}/initial_failure.log").decode().replace("\r\n", "\n")
        description = meta["description"]
        template = description
        if entry["category"] == "config":
            template = re.sub(r"-?\d+", "{number}", description)
        test_tree = ast.parse(tests)
        inputs = {
            ast.dump(node.args[0])
            for node in ast.walk(test_tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "solve" and node.args
        }
        tasks.append({
            "id": entry["id"], "split": entry["split"], "category": entry["category"],
            "description": description, "template": template, "editable": editable,
            # Only the generated module number in the import is normalized.
            "tests": re.sub(r"(?m)^from src\.repair_\d+ import", "from src.repair import", tests),
            "distinct_test_inputs": len(inputs),
            "test_methods": sum(isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
                                for n in ast.walk(test_tree)),
            "editable_files": len(editable),
            "editable_lines": sum(len(body.splitlines()) for body in editable),
            "log_lf_chars": len(log),
        })
    return tasks


def summarize(tasks):
    result = {}
    dev = [t for t in tasks if t["split"] == "development"]
    public = [t for t in tasks if t["split"] == "public"]
    for split, rows in (("development", dev), ("public", public)):
        result[split] = {
            "count_by_category": dict(Counter(t["category"] for t in rows)),
            "distinct_descriptions": len({t["description"] for t in rows}),
            "distinct_templates": len({t["template"] for t in rows}),
        }
        for key in ("editable_files", "editable_lines", "log_lf_chars", "test_methods", "distinct_test_inputs"):
            values = [row[key] for row in rows]
            result[split][key + "_min_max"] = [min(values), max(values)]
    for key in ("description", "template", "editable", "tests"):
        seen = {(t["category"], t[key]) for t in dev}
        counts = Counter(t["category"] for t in public if (t["category"], t[key]) in seen)
        result["public_with_development_match_" + key] = dict(counts)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    path = parser.parse_args().archive
    with ZipFile(path) as archive:
        report = summarize(read_tasks(archive))
    report["zip_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    print(json.dumps(report, indent=2))
