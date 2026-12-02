"""P4 diagnostics on maximum published shapes; no performance or score extrapolation."""
import argparse
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent / "official" / "p04"))
import reference


WORKLOADS = [
    dict(family="matrix", M=65536, K=1024, N=1024),
    dict(family="matrix", M=8193, K=1024, N=128),
    dict(family="conv", B=8, Cin=64, Cout=64, H=128, W=128, kernel=3),
    dict(family="conv", B=2, Cin=64, Cout=8, H=16, W=128, kernel=1),
    dict(family="norm", M=65536, D=1024),
    dict(family="norm", M=8193, D=128),
]


def errors(actual, expected):
    # Accumulate the same elementwise and whole-output L2 criteria as check.py
    # without making several dense 256 MiB FP32 temporaries on the host.
    got, ref = actual.view(-1), expected.view(-1)
    violations, squared_error, squared_ref, max_abs = 0, 0., 0., 0.
    for start in range(0, got.numel(), 1024 * 1024):
        part = slice(start, start + 1024 * 1024)
        value = ref[part].float()
        delta = (got[part].float() - value).abs()
        violations += int((~(delta <= 0.02 + 0.02 * value.abs())).sum().item())
        squared_error += float(delta.square().sum(dtype=torch.float64).item())
        squared_ref += float(value.square().sum(dtype=torch.float64).item())
        max_abs = max(max_abs, float(delta.max().item()))
    relative = math.sqrt(squared_error / squared_ref) if squared_ref else max_abs
    return dict(passed=violations == 0 and relative <= 0.02 and actual.dtype == expected.dtype
                and actual.shape == expected.shape, violations=violations, relative_l2=relative,
                max_abs=max_abs)


def host_samples():
    stats = getattr(torch.cuda.memory, "host_memory_stats", None)
    return stats() if stats else {}


def run(workload, index, device, run_pipeline):
    x, params = reference.make_inputs(dict(workload=workload, seed=8500 + index), device)
    if workload["family"] == "norm":
        with torch.random.fork_rng(devices=[]):
            rng = torch.Generator().manual_seed(8700 + index)
            params["weight"].copy_(torch.rand(params["weight"].shape, generator=rng) + .5)
            params["bias"].copy_(torch.rand(params["bias"].shape, generator=rng) - .5)
    rows = []
    previous = snapshot = None
    for call in range(3):
        if call:
            # Keep object identity stable but change all three tensors' contents.
            x.mul_(-.75).add_(.125)
            params["weight"].mul_(-.875)
            params["bias"].add_(.1875)
        expected = reference.run_pipeline(workload, x, params)
        torch.cuda.synchronize(device)
        torch.cuda.reset_peak_memory_stats(device)
        before = torch.cuda.memory_allocated(device)
        reserved_before = torch.cuda.memory_reserved(device)
        reset_host = getattr(torch.cuda.memory, "reset_peak_host_memory_stats", None)
        if reset_host:
            reset_host()
        host_before = host_samples()
        actual = run_pipeline(workload, x, params)
        # Read a copy immediately after return, before any external CUDA sync.
        # Pageable copy also makes the lifetime check independent of allocator reuse.
        immediate = torch.empty(actual.shape, dtype=actual.dtype, device="cpu", pin_memory=False)
        immediate.copy_(actual)
        torch.cuda.synchronize(device)
        peak = torch.cuda.max_memory_allocated(device) - before
        reserved_delta = torch.cuda.max_memory_reserved(device) - reserved_before
        host = host_samples()
        row = dict(call=call, device_workspace_peak_delta_bytes=peak,
                   device_reserved_peak_delta_bytes=reserved_delta,
                   pinned_output_bytes=actual.numel() * actual.element_size() if actual.is_pinned() else 0,
                   previous_output_unchanged=None if previous is None else bool(torch.equal(previous, snapshot)),
                   **errors(immediate, expected))
        for key in ("active_bytes", "allocated_bytes"):
            if reset_host and key + ".peak" in host:
                row["pinned_" + key + "_peak_delta_bytes"] = host[key + ".peak"] - host_before[key + ".current"]
        previous, snapshot = actual, immediate
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="gpu-stress.json")
    parser.add_argument("--submission", type=Path, default=Path(__file__).with_name("candidate.py"))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("stress_candidate", args.submission)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    device = "cuda:0"
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    report = dict(device=torch.cuda.get_device_name(0), torch=str(torch.__version__),
                  submission_sha256=hashlib.sha256(args.submission.read_bytes()).hexdigest(),
                  bfloat16_reduce=torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction,
                  finished=False, workloads=[])
    destination = Path(args.output)
    for index, workload in enumerate(WORKLOADS):
        rows = run(workload, index, device, module.run_pipeline)
        report["workloads"].append(dict(workload=workload, calls=rows))
        destination.write_text(json.dumps(report, indent=2) + "\n")
    report["finished"] = True
    destination.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
