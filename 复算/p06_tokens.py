"""Measure train/dev token counts with the course's pinned Qwen tokenizer.

Requires tokenizers==0.22.2 and Jinja2. Pass the course ZIP and a directory
containing tokenizer.json and tokenizer_config.json from model rev 989aa79.
"""

import argparse
import hashlib
import json
import statistics
from pathlib import Path
from zipfile import ZipFile

from jinja2 import Environment
from tokenizers import Tokenizer, __version__


def summary(counts, limit):
    return {"n": len(counts), "min": min(counts), "median": statistics.median(counts),
            "max": max(counts), "above_limit": sum(n > limit for n in counts)}


def audit(archive_path, tokenizer_dir):
    config_path = tokenizer_dir / "tokenizer_config.json"
    vocab_path = tokenizer_dir / "tokenizer.json"
    config = json.loads(config_path.read_text())
    template = Environment(trim_blocks=True, lstrip_blocks=True).from_string(config["chat_template"])
    tokenizer = Tokenizer.from_file(str(vocab_path))
    report = {
        "tokenizers": __version__,
        "model_revision": "989aa7980e4cf806f80c7fef2b1adb7bc71aa306",
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (archive_path, config_path, vocab_path)},
        "reference_length_definition": "Published solution text plus one assistant EOS token.",
    }
    with ZipFile(archive_path) as archive:
        protocol = json.loads(archive.read("p06/generation.json"))
        for split in ("train", "dev"):
            rows = [json.loads(line) for line in archive.read(f"p06/data/{split}.jsonl").splitlines()]
            prompts, answers = [], []
            for row in rows:
                messages = [{"role": "system", "content": protocol["system_prompt"]},
                            {"role": "user", "content": row["question"]}]
                prompt = template.render(messages=messages, tools=None, add_generation_prompt=True)
                prompts.append(len(tokenizer.encode(prompt, add_special_tokens=False).ids))
                answer = row["answer"] + config["eos_token"]
                answers.append(len(tokenizer.encode(answer, add_special_tokens=False).ids))
            report[split] = {
                "chat_prompt": summary(prompts, protocol["max_input_tokens"]),
                "reference_answer": summary(answers, protocol["max_new_tokens"]),
                "reference_answers_with_calculator_markers":
                    sum("<<" in row["answer"] and ">>" in row["answer"] for row in rows),
            }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("tokenizer_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.archive, args.tokenizer_dir), indent=2))
