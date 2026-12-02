"""Run the frozen repair protocol with HF's direct CUDA safetensors loading."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import tempfile
import time
import zipfile

import run_p2


def load_model(path):
    import torch

    start = time.monotonic()
    # Transformers 4.57.1 maps the torch device context to device_map={"": cuda:0}.
    # Leave this context before tokenization or generation of any actual task.
    with torch.device("cuda:0"):
        generate, environment = original_load_model(path)
    environment["checkpoint_loader"] = "stock_transformers_torch_cuda0_context"
    environment["checkpoint_load_seconds"] = time.monotonic() - start
    environment["load_peak_rss_mib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    environment["allocated_gpu_mib_after_load"] = torch.cuda.memory_allocated() / (1024 ** 2)
    return generate, environment


def check_parity(args):
    from file_mode import repair_files

    args.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(args.package) as bundle:
            for name in bundle.namelist():
                if name.startswith("p02/tasks/public-000/") or name == "p02/check_patch.py":
                    bundle.extract(name, root)
        generate, environment = load_model(args.model)
        task = root / "p02/tasks/public-000"
        record = repair_files(root / "p02/check_patch.py", task, args.output / task.name, generate)
        same = {}
        baseline = args.reference / task.name
        reference_run = json.loads((baseline / "run.json").read_text())
        candidates = sorted(p.name for p in baseline.glob("response-*.txt")) + [reference_run["patch"]]
        for name in candidates:
            ref_bytes = (baseline / name).read_bytes()
            tested = args.output / task.name / name
            same[name] = {
                "matches": tested.is_file() and ref_bytes == tested.read_bytes(),
                "reference_sha256": hashlib.sha256(ref_bytes).hexdigest(),
                "tested_sha256": hashlib.sha256(tested.read_bytes()).hexdigest() if tested.is_file() else None,
            }
        result = {"environment": environment, "repair": record, "byte_comparison": same}
        run_p2.dump(args.output / "parity.json", result)
        if not record["visible_pass"] or not all(entry["matches"] for entry in same.values()):
            raise RuntimeError("Outputs differ; see parity.json")
        print(json.dumps(result, indent=2), flush=True)


original_load_model = run_p2.load_model

if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["parity"]:
        parser = argparse.ArgumentParser()
        parser.add_argument("--package", type=Path, required=True)
        parser.add_argument("--model", required=True)
        parser.add_argument("--reference", type=Path, required=True)
        parser.add_argument("--output", type=Path, required=True)
        check_parity(parser.parse_args(sys.argv[2:]))
    else:
        run_p2.load_model = load_model
        run_p2.main()
