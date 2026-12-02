"""A single-GPU, test-guided local repair trial. See README.md for scope."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from contextlib import contextmanager

from probes import build_probes, public_regression


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def prompt_for(task):
    meta = json.loads((task / "task.json").read_text())
    content = ["Fix the described defect. Preserve existing interfaces. "
               "Only edit listed files. Implement the general contract for other inputs too. "
               "For every changed file print its exact relative path on a line, followed by a triple-backtick "
               "code block containing the COMPLETE corrected file. Do not output tests, diff or explanations.",
               "\nRequired behavior: " + meta["description"]]
    for name in meta["editable_paths"]:
        content.extend(["\nEditable file " + name, (task / "repo" / name).read_text()])
    for test in sorted((task / "repo/tests").glob("test*.py")):
        content.extend(["\nRead-only visible tests", test.read_text()])
    content.extend(["\nInitial failing test output (excerpt)", (task / "initial_failure.log").read_text()[-2000:]])
    return meta, "\n".join(content)


def patch_from_reply(task, allowed, reply):
    reply = reply.rsplit("</think>", 1)[-1].rstrip() + "\n"
    sections = re.split(r"(?m)^[ \t]*```[^\n]*\r?\n", reply)
    corrected = {}
    for index in range(1, len(sections), 2):
        prefix = sections[index - 1].rstrip().splitlines()[-2:]
        names = [p for p in allowed if any(p in line for line in prefix)]
        if len(allowed) == 1 and not names:
            names = allowed
        if len(names) != 1 or names[0] in corrected:
            raise ValueError("Cannot associate code block with a unique editable file")
        corrected[names[0]] = sections[index].lstrip("\r\n").rstrip("\r\n") + "\n"
    if not corrected:
        raise ValueError("No fenced replacement file found")
    result = []
    for name, new in corrected.items():
        # ZIP sources may be CRLF. Git matches context and removed lines byte-for-byte.
        old = (task / "repo" / name).read_bytes().decode()
        if "\r\n" in old:
            new = new.replace("\r\n", "\n").replace("\n", "\r\n")
        result.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "a/" + name, "b/" + name))
    if not result:
        raise ValueError("No changed lines")
    return "".join(result).encode()


def verify(checker, task, patch, output, regression=None):
    command = [sys.executable, str(checker), "--task", str(task), "--patch", str(patch), "--output", str(output)]
    if regression:
        command += ["--regression", str(regression)]
    subprocess.run(command, check=True, timeout=120, capture_output=True)
    return json.loads(output.read_text())


def load_model(path):
    import torch
    import transformers
    if not torch.cuda.is_available():
        raise RuntimeError("The measured pilot requires a CUDA device.")
    tokenizer = transformers.AutoTokenizer.from_pretrained(path, local_files_only=True)
    config = transformers.AutoConfig.from_pretrained(path, local_files_only=True)
    architectures = getattr(config, "architectures", None) or []
    if any("ConditionalGeneration" in name for name in architectures):
        loader = transformers.AutoModelForImageTextToText
    else:
        loader = transformers.AutoModelForCausalLM
    model = loader.from_pretrained(path, torch_dtype=torch.bfloat16, local_files_only=True).to("cuda").eval()
    model_info = dict(model_path=Path(path).name, model_type=config.model_type, architectures=architectures,
                      gpu=torch.cuda.get_device_name(), python=sys.version, torch=torch.__version__,
                      cuda=torch.version.cuda, transformers=transformers.__version__,
                      model_parameters=sum(p.numel() for p in model.parameters()), dtype="bfloat16")

    def generate(prompt, prefill=""):
        messages = [{"role": "user", "content": prompt}]
        formatted = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                                  enable_thinking=False)
        batch = tokenizer(formatted + prefill, return_tensors="pt", add_special_tokens=False).to("cuda")
        with torch.inference_mode():
            generated = model.generate(**batch, max_new_tokens=768, do_sample=False,
                                       pad_token_id=tokenizer.eos_token_id, use_cache=True)
        ids = generated[0, batch["input_ids"].shape[1]:]
        return tokenizer.decode(ids, skip_special_tokens=True), len(ids)

    return generate, model_info


@contextmanager
def time_limit(seconds):
    def exceeded(signum, frame):
        raise TimeoutError("120-second task limit exceeded")
    old = signal.signal(signal.SIGALRM, exceeded)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def repair(checker, task, output, generate):
    output.mkdir()
    begin = time.monotonic()
    record = {"id": task.name, "attempts": [], "visible_pass": False}
    try:
        with time_limit(120):
            meta, prompt = prompt_for(task)
            for attempt in (1, 2):
                reply, new_tokens = generate(prompt)
                (output / f"response-{attempt}.txt").write_text(reply)
                item = {"attempt": attempt, "generated_tokens": new_tokens}
                record["attempts"].append(item)
                try:
                    patch = patch_from_reply(task, meta["editable_paths"], reply)
                except ValueError as exc:
                    item["output_error"] = str(exc)
                    prompt += "\nPrevious answer did not parse: " + str(exc) + ". Return the required files with full paths and code fences."
                    continue
                patch_path = output / f"attempt-{attempt}.diff"
                patch_path.write_bytes(patch)
                checked = verify(checker, task, patch_path, output / f"validation-{attempt}.json")
                item["visible_pass"] = checked["passed"]
                if checked["passed"]:
                    record.update(visible_pass=True, patch=patch_path.name)
                    break
                prompt += "\nPrevious answer:\n" + reply + "\nVisible validation failed:\n" + str(checked)[-2200:]
    except (TimeoutError, subprocess.TimeoutExpired, RuntimeError, ValueError) as exc:
        record["error"] = str(exc)
    record["seconds"] = time.monotonic() - begin
    if record["seconds"] > 120:
        record["visible_pass"] = False
    dump(output / "run.json", record)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--per-file", action="store_true", help="Generate one replacement per editable file")
    args = parser.parse_args()
    start = time.monotonic()
    args.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Deliberately skip all solved development examples and every reference artifact.
        with zipfile.ZipFile(args.package) as bundle:
            for name in bundle.namelist():
                if name.startswith("p02/tasks/") or name == "p02/check_patch.py":
                    bundle.extract(name, root)
        checker = root / "p02/check_patch.py"
        tasks = sorted((root / "p02/tasks").iterdir())
        blind = {}
        for task in tasks:
            blind[task.name] = public_regression(task.name)
        for task, evaluator in build_probes(root / "probes"):
            blind[task.name] = evaluator
            tasks.append(task)
        generate, environment = load_model(args.model)
        environment["package_sha256"] = hashlib.sha256(args.package.read_bytes()).hexdigest()
        environment["setup_seconds"] = time.monotonic() - start
        dump(args.output / "environment.json", environment)
        solver = repair
        if args.per_file:
            from file_mode import repair_files
            solver = repair_files
        records = []
        for task in tasks:
            record = solver(checker, task, args.output / task.name, generate)
            records.append(record)
            print(task.name, record["visible_pass"], round(record["seconds"], 2), flush=True)
        # Independent tests are invoked only AFTER freezing every response.
        # No held-out outcome is available to the candidate or retry loop.
        for task, record in zip(tasks, records):
            record["independent_pass"] = False
            if record["visible_pass"]:
                output = args.output / task.name
                tests = root / f"blind-{task.name}.py"
                tests.write_text(blind[task.name])
                independent = verify(checker, task, output / record["patch"], output / "independent.json", tests)
                record["independent_pass"] = independent["passed"]
        dump(args.output / "summary.json", {"elapsed_seconds": time.monotonic() - start,
                                             "tasks": records})
        print("Completed", len(records), "tasks", flush=True)


if __name__ == "__main__":
    main()
