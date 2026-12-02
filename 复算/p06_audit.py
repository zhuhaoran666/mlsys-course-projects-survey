"""Audit the published P06 splits and official scorer on a CPU, using the standard library.

curl -fL https://mlsys.github.io/projects/downloads/p06-public.zip -o /tmp/p06-public.zip
python3 -B p06_audit.py /tmp/p06-public.zip --verify-upstream > p06_audit.json

Omit --verify-upstream for an offline package audit. No model or test predictions are used.
"""

import argparse
from decimal import Decimal
from fractions import Fraction
import hashlib
from itertools import combinations
import json
from pathlib import Path
import platform
import unicodedata
from urllib.request import urlopen
from zipfile import ZipFile


PACKAGE_URL = "https://mlsys.github.io/projects/downloads/p06-public.zip"
PACKAGE_SHA256 = "d9cb4991512a005d450eec2c02d5136a9579d5a9391bd0d0937e577535350909"
UPSTREAM_SHA256 = {
    "train": "17f347dc51477c50d4efb83959dbb7c56297aba886e5544ee2aaed3024813465",
    "test": "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14",
}
SPLITS = ("train", "dev", "test")


def read_rows(blob):
    return [json.loads(line) for line in blob.splitlines() if line.strip()]


def official_functions(package, member):
    # Use the original functions from the hash-verified official archive.
    namespace = {"__name__": "p06_audit_official"}
    exec(compile(package.read(member), member, "exec"), namespace)
    return namespace


def audit_splits(package, rows, manifest, number):
    summaries, sets = {}, {}
    for split, records in rows.items():
        ids = [r["id"] for r in records]
        questions = [r["question"] for r in records]
        sets[split] = {
            "id": set(ids),
            "raw_question": set(questions),
            "normalized_question": {
                " ".join(unicodedata.normalize("NFKC", q).casefold().split()) for q in questions
            },
        }
        summary = {
            "rows": len(ids),
            "manifest_count_matches": manifest["counts"][split] == len(records),
            "manifest_ids_match_in_order": manifest["ids"][split] == ids,
            "excess_rows_over_unique_values": {
                key: len(records) - len(distinct) for key, distinct in sets[split].items()
            },
            "rows_with_answer_field": sum("answer" in r for r in records),
        }
        if split in ("train", "dev"):
            summary["parseable_reference_answers"] = sum(number(r["answer"]) is not None for r in records)
            summary["answers_with_nonempty_text_before_final_marker"] = sum(
                "####" in r["answer"] and bool(r["answer"].rsplit("####", 1)[0].strip())
                for r in records
            )
        summaries[split] = summary

    # The real test answer file is only audited for ID coverage. Never pass it to score().
    key_ids = [r["id"] for r in read_rows(package.read("p06/data/test_answers.jsonl"))]
    intersections = {
        f"{a}_vs_{b}": {key: len(s & sets[b][key]) for key, s in sets[a].items()}
        for a, b in combinations(SPLITS, 2)
    }
    return {
        "splits": summaries,
        "pairwise_shared_distinct_values": intersections,
        "text_normalization": "Unicode NFKC, casefold, split on whitespace, join with one space",
        "test_key_rows": len(key_ids),
        "test_key_unique_ids": len(set(key_ids)),
        "test_key_ids_equal_question_ids": set(key_ids) == sets["test"]["id"],
    }


def verify_upstream(rows, commit):
    reports = {}
    for source, splits in (("train", ("train", "dev")), ("test", ("test",))):
        url = (f"https://raw.githubusercontent.com/openai/grade-school-math/{commit}/"
               f"grade_school_math/data/{source}.jsonl")
        with urlopen(url, timeout=30) as response:
            blob = response.read()
        digest = hashlib.sha256(blob).hexdigest()
        if digest != UPSTREAM_SHA256[source]:
            raise ValueError(f"Unexpected bytes for pinned upstream {source}")
        lines = blob.splitlines()
        matches = {}
        for split in splits:
            counts = {"question_equal": 0}
            if split != "test":
                counts["reference_answer_equal"] = 0
            for row in rows[split]:
                prefix, index = row["id"].rsplit("-", 1)
                if prefix != f"gsm8k-{source}" or not index.isdecimal():
                    raise ValueError(f"Unexpected source ID format in {split}")
                original = json.loads(lines[int(index)])
                counts["question_equal"] += original["question"] == row["question"]
                if split != "test":
                    counts["reference_answer_equal"] += original["answer"] == row["answer"]
            matches[split] = counts
        reports[source] = {"url": url, "sha256": digest, "rows": len(lines),
                           "matches_at_zero_based_id_suffix": matches}
    return reports


def synthetic_parser_checks(evaluator):
    examples = [
        ("last marker", "#### 5\nrevised #### +4.2e1", "42"),
        ("signed decimal", "result #### -.50", "-0.5"),
        ("thousands separator", "result #### 1,234.00", "1234"),
        ("internal whitespace removed", "result #### 4 2", "42"),
        ("trailing decimal point", "result #### 42.", "42"),
        ("missing marker", "result 42", None),
        ("trailing unit", "result #### 42 apples", None),
        ("fraction", "result #### 1/2", None),
        ("nonfinite", "result #### NaN", None),
        ("empty last marker", "#### 42\n#### ", None),
        ("non-string", 42, None),
    ]
    outcomes = []
    for label, response, expected in examples:
        parsed = evaluator["number"](response)
        reference = Decimal(expected) if expected is not None else None
        assert parsed == reference, label
        outcomes.append({"case": label, "synthetic_response": response,
                         "parsed_decimal": None if parsed is None else str(parsed)})
    questions = [{"id": f"synthetic-{i}"} for i in range(32)]
    answers = [dict(q, answer="synthetic #### 42") for q in questions]
    predictions = [dict(q, response=r) for q, r in zip(questions, ["#### 42", "#### +42.0", "42", "#### 9"])]
    score = evaluator["score"](questions, answers, predictions)
    assert (score["submitted"], score["correct"], score["accuracy"]) == (4, 2, 2 / 32)
    rejected = {}
    for label, extra in (("duplicate_prediction_id", predictions[0]), ("unknown_prediction_id", {"id": "extra"})):
        try:
            evaluator["score"](questions, answers, predictions + [extra])
        except ValueError as error:
            rejected[label] = str(error)
        else:
            raise AssertionError(f"{label} should be rejected")
    return {"number": outcomes, "fixed_denominator_synthetic_case": {
        k: score[k] for k in ("required", "submitted", "correct", "accuracy")
    }, "rejected_synthetic_cases": rejected}


def check_score_lattice(task_score):
    # Enumerate every possible pair of 32-question counts, separately for each workflow.
    invalid = {"accuracy": 1, "base": 0, "valid": False}
    for base in range(33):
        for correct in range(33):
            accuracy = Fraction(correct, 32)
            learning = max(0, min(1, Fraction(5 * (correct - base), 16)))
            valid = {"accuracy": float(accuracy), "base": base / 32, "valid": True}
            assert task_score("p06", valid, invalid) == 15 * accuracy + Fraction(15, 2) * learning
            assert task_score("p06", invalid, valid) == 45 * accuracy + Fraction(45, 2) * learning
    assert task_score("p06", invalid, invalid) == 0
    gains = []
    for delta in range(-1, 6):
        learning = max(0, min(1, Fraction(5 * delta, 16)))
        gains.append({"net_additional_correct": delta, "L": str(learning),
                      "public_gain_points": float(Fraction(15, 2) * learning),
                      "hidden_gain_points": float(Fraction(45, 2) * learning)})
    return {
        "official_scores_checked_per_workflow": 33 ** 2,
        "one_correct_accuracy_step": "1/32",
        "one_correct_accuracy_points": {"public": 15 / 32, "hidden": 45 / 32},
        "gains_when_artifact_checks_pass_and_RL_updates_are_genuine": gains,
        "minimum_hidden_correct_for_bonus_if_other_completion_conditions_pass": "max(8, hidden_base_correct)",
        "gain_saturation_requires": "net +4 correct, feasible only when baseline correct <= 28",
    }


def bernoulli_examples():
    return {
        "assumptions": ("Hypothetical iid trials conditional on one prompt, binary correctness reward, "
                        "group-mean centering. A constant reward group has zero centered task advantage."),
        "probability_formula": "p**G + (1-p)**G",
        "zero_variance_probability": [
            {"p": p, "G": g, "probability": round(p ** g + (1 - p) ** g, 8)}
            for p in (0.1, 0.5) for g in (2, 4, 8)
        ],
        "scope": "Analytical examples only. Prompt heterogeneity, dependent samples or additional reward terms change this calculation.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--verify-upstream", action="store_true", help="verify release ID indices against pinned GSM8K data")
    args = parser.parse_args()
    digest = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    if digest != PACKAGE_SHA256:
        raise ValueError("P06 archive differs from the release audited by this script")
    with ZipFile(args.archive) as package:
        rows = {s: read_rows(package.read(f"p06/data/{s}.jsonl")) for s in SPLITS}
        manifest = json.loads(package.read("p06/data/split_manifest.json"))
        evaluator = official_functions(package, "p06/evaluate.py")
        result = {
            "runtime": {"python": platform.python_version(), "device": "CPU, Python standard library"},
            "package_url": PACKAGE_URL, "package_sha256": digest,
            "inputs_sha256": {name: hashlib.sha256(package.read(name)).hexdigest() for name in (
                "p06/README.md", "p06/contract.json", "p06/generation.json", "p06/training_record.example.json",
                "p06/data/split_manifest.json", "p06/data/train.jsonl", "p06/data/dev.jsonl",
                "p06/data/test.jsonl", "p06/data/test_answers.jsonl", "p06/evaluate.py",
                "common/models.lock.json", "common/protocol.json", "common/scoring.py")},
            "source_commit_in_manifest": manifest["source_commit"],
            "model": manifest["start_model"], "revision": manifest["model_revision"],
            "generation": json.loads(package.read("p06/generation.json")),
            "partition_audit": audit_splits(package, rows, manifest, evaluator["number"]),
            "upstream": verify_upstream(rows, manifest["source_commit"]) if args.verify_upstream else "unchecked",
            "evaluator_synthetic_checks": synthetic_parser_checks(evaluator),
            "exact_scoring": check_score_lattice(official_functions(package, "common/scoring.py")["task_score"]),
            "group_reward_examples": bernoulli_examples(),
            "uses_from_release_readme": {
                "train": "Reference answers support reward computation for this workflow's training questions.",
                "dev": "Held out from updates and used for checkpoint selection.",
                "test": "Held out for final initial/final checkpoint evaluation under fixed generation settings.",
                "hidden": "Independently train from the same pinned starting model on a new, disjoint split.",
            },
            "limits": [
                "ID and exact/normalized-text equality do not establish statistical independence or rule out paraphrases, shared templates, or pretraining exposure.",
                "The hidden split and its disjointness were unavailable for local verification.",
                "The real test key contributed only file hash and ID coverage. Synthetic inputs alone were passed to the official evaluator.",
                "No model loading, generation, training, checkpoint, empirical reward, accuracy, accelerator timing, or official score was produced.",
            ],
        }
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
