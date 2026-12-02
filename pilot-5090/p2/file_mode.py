"""Single-file response protocol for small instruct models. No task-specific rules."""
import ast
import difflib
import json
from pathlib import Path
import re
import subprocess
import time
import tomllib


def choose_body(reply, name, original):
    ext = Path(name).suffix
    snippets = re.split(r"(?m)^[ \t]*```[^\n]*\r?(?:\n|$)", reply.strip())
    last_error = "empty answer"
    required_funcs = {node.name for node in ast.parse(original).body
                      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))} if ext == ".py" else set()
    for snippet in snippets:
        text = snippet.strip("\n").rstrip()
        if not text or text.strip() == name:
            continue
        try:
            if ext == ".py":
                tree = ast.parse(text)
                names = {node.name for node in tree.body
                         if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
                if not required_funcs <= names:
                    raise ValueError("Missing an existing function")
            elif ext == ".json":
                json.loads(text)
            elif ext == ".toml":
                tomllib.loads(text)
        except (SyntaxError, ValueError) as error:
            last_error = str(error)
            continue
        return text + "\n"
    raise ValueError("No complete parseable replacement for " + name + ": " + last_error)


def code_prompt(task, meta, target):
    sections = ["You are fixing a software bug. The corrected repository must implement this contract:",
                meta["description"], "\nCurrent repository:"]
    for path in meta["editable_paths"]:
        sections += [path, (task / "repo" / path).read_text()]
    for test in sorted((task / "repo/tests").glob("test*.py")):
        sections += ["Read-only tests:", test.read_text()]
    sections += ["Last part of the initial test log:", (task / "initial_failure.log").read_text()[-1200:],
                 "Write the full corrected contents of " + target + " only. "
                 "Preserve interfaces and implement the general specification. If this file is already correct, "
                 "return it unchanged. Put just the actual contents in the open code block."]
    return "\n".join(sections)


def repair_files(checker, task, output, generate):
    from run_p2 import dump, time_limit, verify
    output.mkdir()
    begin = time.monotonic()
    record = {"id": task.name, "attempts": [], "visible_pass": False}
    feedback = ""
    try:
        with time_limit(120):
            meta = json.loads((task / "task.json").read_text())
            for attempt in (1, 2):
                fields = []
                item = {"attempt": attempt, "generated_tokens": 0}
                record["attempts"].append(item)
                for key, name in enumerate(meta["editable_paths"]):
                    lang = {".py": "python", ".json": "json", ".toml": "toml"}[Path(name).suffix]
                    prompt = code_prompt(task, meta, name) + feedback
                    reply, n = generate(prompt, "```" + lang + "\n")
                    item["generated_tokens"] += n
                    (output / f"response-{attempt}-{key}.txt").write_text(reply)
                    old = (task / "repo" / name).read_bytes().decode()
                    try:
                        body = choose_body(reply, name, old)
                    except ValueError as error:
                        # Keep a file unchanged when no complete replacement was emitted.
                        item.setdefault("format_errors", {})[name] = str(error)
                        continue
                    if "\r\n" in old:
                        body = body.replace("\r\n", "\n").replace("\n", "\r\n")
                    fields.extend(difflib.unified_diff(old.splitlines(True), body.splitlines(True),
                                                       "a/" + name, "b/" + name))
                if not fields:
                    feedback = "\nPrevious attempt produced no applicable edits. Fix the defect described above."
                    item["output_error"] = "No applicable edit"
                    continue
                patch = output / f"attempt-{attempt}.diff"
                patch.write_bytes("".join(fields).encode())
                checked = verify(checker, task, patch, output / f"validation-{attempt}.json")
                item["visible_pass"] = checked["passed"]
                if checked["passed"]:
                    record.update(visible_pass=True, patch=patch.name)
                    break
                feedback = "\nPrior proposed patch:\n" + "".join(fields) + "\nIts visible verification failed:\n" + str(checked)[-1800:]
    except (TimeoutError, subprocess.TimeoutExpired, RuntimeError, ValueError) as exc:
        record["error"] = str(exc)
    record["seconds"] = time.monotonic() - begin
    if record["seconds"] > 120:
        record["visible_pass"] = False
    dump(output / "run.json", record)
    return record
