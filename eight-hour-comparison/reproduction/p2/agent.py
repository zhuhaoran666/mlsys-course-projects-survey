"""Four predeclared, task-independent repair strategies. Only visible tests feed back."""
import difflib
import json
import re
import subprocess
import time

STRATEGIES = ("rewrite", "edit", "plan-rewrite", "plan-edit")


def context(task, meta):
    sections = ["Required behavior:", meta["description"]]
    for name in meta["editable_paths"]:
        sections += ["Editable file " + name, (task / "repo" / name).read_text()]
    for test in sorted((task / "repo/tests").glob("test*.py")):
        sections += ["Read-only visible test " + test.name, test.read_text()]
    sections += ["Initial failure:", (task / "initial_failure.log").read_text()[-1800:]]
    return "\n".join(sections)


def edits(task, meta, reply):
    # A replacement must match exactly one location within an allowed original file.
    pattern = r"(?ms)^FILE ([^\n]+)\n<<<<<<< SEARCH\n(.*?)^=======\n(.*?)^>>>>>>> REPLACE[ \t]*$"
    changed = {}
    for raw_path, old, new in re.findall(pattern, reply):
        path = raw_path.strip()
        if path not in meta["editable_paths"]:
            raise ValueError("Invalid path " + path)
        source = changed.get(path, (task / "repo" / path).read_text())
        if not old.strip() or source.count(old) != 1:
            raise ValueError("SEARCH must match one unique block in " + path)
        changed[path] = source.replace(old, new, 1)
    if not changed:
        raise ValueError("No FILE/SEARCH/REPLACE block parsed")
    return changed


def make_patch(task, replacements):
    lines = []
    for name, content in replacements.items():
        old = (task / "repo" / name).read_bytes().decode()
        if "\r\n" in old:
            content = content.replace("\r\n", "\n").replace("\n", "\r\n")
        lines.extend(difflib.unified_diff(old.splitlines(True), content.splitlines(True),
                                          "a/" + name, "b/" + name))
    if not lines:
        raise ValueError("No changed lines")
    return "".join(lines).encode()


EDIT_RULES = """Repair the general contract with minimal changes, jointly reasoning about all files.
Write a separate exact replacement block for each edit, using this literal format:
FILE src/example.py
<<<<<<< SEARCH
    return old_value
=======
    return corrected_value
>>>>>>> REPLACE
Actual SEARCH snippets must occur verbatim in the specified editable file. Include all lines
of each block, retain indentation, change only files that need edits, and print no explanation.
"""


def solve(checker, task, output, generate, strategy, max_seconds=120):
    from run_p2 import dump, time_limit, verify
    from file_mode import code_prompt, choose_body
    start = time.monotonic()
    output.mkdir(parents=True)
    record = {"id": task.name, "strategy": strategy, "attempts": [], "visible_pass": False}
    meta = json.loads((task / "task.json").read_text())
    feedback = ""
    try:
        with time_limit(max_seconds):
            shared = context(task, meta)
            plan = ""
            if strategy.startswith("plan-"):
                prompt = (shared + "\nDiagnose the underlying cause. Trace a failing input through the functions, "
                          "identify exact statements to change and list edge cases that must remain correct. "
                          "Write a brief implementation plan, not code (at most 110 words).")
                plan, n = generate(prompt)
                record["plan_tokens"] = n
                (output / "diagnosis.txt").write_text(plan)
                plan = "\nPrevious code analysis (verify it against the actual files):\n" + plan
            for attempt in (1, 2):
                stats = {"attempt": attempt, "generated_tokens": 0}
                record["attempts"].append(stats)
                replacements = {}
                if strategy.endswith("rewrite"):
                    for index, name in enumerate(meta["editable_paths"]):
                        lang = name.split(".")[-1]
                        lang = "python" if lang == "py" else lang
                        reply, n = generate(code_prompt(task, meta, name) + plan + feedback, "```" + lang + "\n")
                        stats["generated_tokens"] += n
                        (output / f"reply-{attempt}-{index}.txt").write_text(reply)
                        try:
                            replacements[name] = choose_body(reply, name, (task / "repo" / name).read_text())
                        except ValueError as exc:
                            stats.setdefault("errors", {})[name] = str(exc)
                else:
                    reply, n = generate(shared + plan + feedback + "\n" + EDIT_RULES)
                    stats["generated_tokens"] += n
                    (output / f"reply-{attempt}.txt").write_text(reply)
                    try:
                        replacements = edits(task, meta, reply)
                    except ValueError as exc:
                        stats["error"] = str(exc)
                try:
                    patch = make_patch(task, replacements)
                except ValueError as exc:
                    stats["patch_error"] = str(exc)
                    feedback = "\nPrevious response failed to produce applicable edits: " + str(stats.get("error", exc))
                    continue
                target = output / f"candidate-{attempt}.diff"
                target.write_bytes(patch)
                verdict = verify(checker, task, target, output / f"visible-{attempt}.json")
                stats["visible_pass"] = verdict["passed"]
                if verdict["passed"]:
                    record.update(visible_pass=True, patch=target.name)
                    break
                feedback = ("\nPreviously attempted patch:\n" + patch.decode() +
                            "\nThose edits failed these visible tests:\n" + str(verdict)[-2100:])
    except (TimeoutError, subprocess.TimeoutExpired, ValueError) as exc:
        record["error"] = str(exc)
        record["budget_interrupted"] = isinstance(exc, TimeoutError) and max_seconds < 119.9
    record["seconds"] = time.monotonic() - start
    if record["seconds"] > 120:
        record["visible_pass"] = False
    dump(output / "repair.json", record)
    return record
