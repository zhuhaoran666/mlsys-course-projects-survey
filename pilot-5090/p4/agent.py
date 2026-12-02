"""Generate and time legal transformations of the course's sequential pipeline on 5090."""
import argparse
import inspect
import json
import math
import statistics
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F


def matmul_fp32(x, weight):
    try:
        return torch.mm(x, weight, out_dtype=torch.float32)
    except TypeError:
        return torch.mm(x.float(), weight.float())


def change(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f"Unexpected reference version near {old!r}")
    return code.replace(old, new)


def generate(reference, name, tile):
    code = inspect.getsource(reference.run_pipeline)
    code = change(code, "def run_pipeline(", f"def {name}(")
    if not tile:
        return code
    code = change(code, "device='cpu')", "device='cpu', pin_memory=True)")
    code = change(code, "1 if family=='conv' else 4096", f"len(inputs_cpu) if family=='conv' else {tile}")
    code = change(code, ".to(weight.device).float()", ".to(weight.device, non_blocking=True)")
    code = change(code, "x @ weight.float()", "matmul_fp32(x, weight)")
    code = change(code, "F.conv2d(x,weight.float(),bias.float()", "F.conv2d(x,weight,bias")
    code = change(code, "F.layer_norm(x,", "F.layer_norm(x.float(),")
    code = change(code, ".copy_(y.to(torch.bfloat16).cpu())",
                  ".copy_(y.to(torch.bfloat16), non_blocking=True)")
    return change(code, "return output", "torch.cuda.current_stream(weight.device).synchronize()\n    return output")


def measure(fn, args):
    times = []
    for _ in range(6):
        torch.cuda.synchronize()
        start = time.perf_counter()
        result = fn(*args)
        torch.cuda.synchronize()
        times.append(time.perf_counter() - start)
    return result, statistics.median(times[1:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False, parents=True)
    sys.path.insert(0, str(args.official.resolve()))
    import reference
    from check import same

    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    # Six tuning shapes are distinct from the subsequent public and held-out cases.
    tuning = [
        dict(family="matrix", M=2305, K=256, N=256),
        dict(family="matrix", M=12543, K=512, N=512),
        dict(family="conv", B=2, Cin=32, Cout=32, H=64, W=32, kernel=1),
        dict(family="conv", B=4, Cin=16, Cout=32, H=64, W=64, kernel=3),
        dict(family="norm", M=3201, D=256),
        dict(family="norm", M=13313, D=512),
    ]
    definitions, candidates, scores, records = [], {}, {}, []
    for tile in (0, 2048, 8192):
        name = f"pipeline_{tile}"
        definition = generate(reference, name, tile)
        namespace = {"torch": torch, "F": F, "matmul_fp32": matmul_fp32}
        exec(compile(definition, f"<{name}>", "exec"), namespace)
        definitions.append(definition)
        candidates[name] = namespace[name]
    for index, workload in enumerate(tuning):
        family = workload["family"]
        args_gpu = (workload, *reference.make_inputs({"seed": 92301+index, "workload": workload}, "cuda:0"))
        expected, baseline = measure(candidates["pipeline_0"], args_gpu)
        for name, fn in candidates.items():
            try:
                actual, seconds = measure(fn, args_gpu)
                passed = bool(same(actual, expected))
                row = dict(name=name, workload=workload, passed=passed, speedup=baseline/seconds)
            except Exception as exc:
                row = dict(name=name, workload=workload, passed=False, error=repr(exc))
            records.append(row)
            scores.setdefault(family, {}).setdefault(name, []).append(
                math.log2(row["speedup"]) if row["passed"] else float("-inf"))
    choices = {family: max(options, key=lambda name: sum(options[name])) for family, options in scores.items()}
    entry = "\ndef run_pipeline(workload, inputs_cpu, params_device):\n    return {" + ", ".join(
        f"{family!r}: {name}" for family, name in choices.items()) + "}[workload['family']](workload, inputs_cpu, params_device)\n"
    (args.output/"submission.py").write_text("import torch\nimport torch.nn.functional as F\n"+inspect.getsource(matmul_fp32)+"\n"+"\n".join(definitions)+entry)
    (args.output/"selection.json").write_text(json.dumps(dict(choices=choices, tuning=records), indent=2))
    print(choices)


if __name__ == "__main__":
    main()
