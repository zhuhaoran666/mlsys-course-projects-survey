"""Recompute P04 BF16 payloads and a hypothetical pipeline on the CPU.

python3 p04_traffic.py /path/to/p04-public.zip > p04_traffic.json
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile


def tensor_shapes(workload):
    if workload["family"] == "matrix":
        return [workload["M"], workload["K"]], [workload["M"], workload["N"]]
    if workload["family"] == "conv":
        b, h, w = workload["B"], workload["H"], workload["W"]
        return [b, workload["Cin"], h, w], [b, workload["Cout"], h, w]
    if workload["family"] == "norm":
        return [workload["M"], workload["D"]], [workload["M"], workload["D"]]
    raise ValueError(f"Unknown workload family {workload['family']}")


def stage_times(units, input_chunk_bytes, output_chunk_bytes, args):
    # One decimal GB/s transfers 1,000 bytes in one microsecond.
    total_units = sum(units)
    h2d = [args.copy_startup_us + size / (1_000 * args.h2d_GBps)
           for size in input_chunk_bytes]
    compute = [args.compute_startup_us + args.compute_work_us * n / total_units for n in units]
    d2h = [args.copy_startup_us + size / (1_000 * args.d2h_GBps)
           for size in output_chunk_bytes]
    serial = sum(h2d) + sum(compute) + sum(d2h)

    # All inputs are ready at t=0. Fixed chunk order, one compute engine, enough buffers.
    # On a shared copy engine, moving every H2D ahead of ready D2Hs frees compute
    # dependencies earlier; D2Hs are terminal operations. Drain them in FIFO order.
    h2d_end = compute_end = duplex_end = 0.0
    shared_end = sum(h2d)
    for h, c, d in zip(h2d, compute, d2h):
        h2d_end += h
        compute_end = max(h2d_end, compute_end) + c
        duplex_end = max(compute_end, duplex_end) + d
        shared_end = max(compute_end, shared_end) + d
    return {
        "serial_us": round(serial, 6),
        "one_shared_copy_engine_us": round(shared_end, 6),
        "two_directional_copy_engines_us": round(duplex_end, 6),
        "same_partition_serial_over_shared": round(serial / shared_end, 6),
        "same_partition_serial_over_duplex": round(serial / duplex_end, 6),
    }


def audit_case(case, is_performance, args):
    w = case["workload"]
    source, target = tensor_shapes(w)
    # BF16 tensors are transferred before expanding to FP32 and after rounding back.
    input_unit_bytes = 2 * math.prod(source[1:])
    output_unit_bytes = 2 * math.prod(target[1:])
    units = source[0]
    block = 1 if w["family"] == "conv" else 4096  # p04/reference.py:27
    baseline = [min(block, units - first) for first in range(0, units, block)]
    record = {
        "id": case["id"], "seed": case["seed"], "workload": w,
        "input_shape": source, "output_shape": target,
        "h2d_payload_bytes": 2 * math.prod(source), "d2h_payload_bytes": 2 * math.prod(target),
        "baseline_chunk_capacity": block, "baseline_chunk_units": baseline,
        "baseline_chunk_count": len(baseline),
    }
    if is_performance:
        balanced = [(units + 1) // 2, units // 2]
        partitions = {"baseline": baseline, "whole_call": [units]}
        if units >= 2 and balanced != baseline:
            partitions["balanced_two"] = balanced
        if units >= 4:
            small, remainder = divmod(units, 4)
            partitions["balanced_four"] = [small + (i < remainder) for i in range(4)]
        record["model_by_partition"] = {}
        for name, lengths in partitions.items():
            h2d = [n * input_unit_bytes for n in lengths]
            d2h = [n * output_unit_bytes for n in lengths]
            assert sum(h2d) == record["h2d_payload_bytes"]
            assert sum(d2h) == record["d2h_payload_bytes"]
            record["model_by_partition"][name] = {
                "chunk_units": lengths, "h2d_payload_bytes": h2d, "d2h_payload_bytes": d2h,
                **stage_times(lengths, h2d, d2h, args),
            }
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--h2d-GBps", type=float, default=20.0, help="decimal GB/s")
    parser.add_argument("--d2h-GBps", type=float, default=20.0, help="decimal GB/s")
    parser.add_argument("--copy-startup-us", type=float, default=5.0, help="per directional transfer")
    parser.add_argument("--compute-startup-us", type=float, default=3.0, help="per compute chunk")
    parser.add_argument("--compute-work-us", type=float, default=100.0,
                        help="hypothetical useful compute time per complete shape; shared by all families")
    args = parser.parse_args()
    parameters = {k: v for k, v in vars(args).items() if k != "archive"}
    if (not all(math.isfinite(v) and v >= 0 for v in parameters.values())
            or min(args.h2d_GBps, args.d2h_GBps) <= 0):
        parser.error("Bandwidths must be finite and positive; times must be finite and nonnegative")
    with ZipFile(args.archive) as archive:
        data = json.loads(archive.read("p04/cases.json"))
        contract = json.loads(archive.read("p04/contract.json"))
    calls_per_shape = 2 * data["rounds"] * (data["warmups"] + data["measurements"])
    performance = [audit_case(case, True, args) for case in data["performance"]]
    public_calls = calls_per_shape * len(performance)
    assert public_calls == contract["counts"]["performance_calls_both"][0]
    result = {
        "source": {
            "course": "https://mlsys.github.io/projects/#project-4",
            "archive": "https://mlsys.github.io/projects/downloads/p04-public.zip",
            "zip_sha256": hashlib.sha256(args.archive.read_bytes()).hexdigest(),
            "entries": ["p04/cases.json", "p04/reference.py:5-34", "p04/check.py:22-50,65-119",
                        "p04/contract.json", "p04/README.md:19-48"],
        },
        "scope": "CPU arithmetic on public shapes and a hypothetical schedule. No accelerator timing.",
        "traffic_scope": "One BF16 input and output crossing per call. Weights/bias are on device. "
                         "The baseline also copies its temporary CPU result into the final CPU tensor. "
                         "Host copies, link framing and device-local traffic are excluded from payload bytes.",
        "protocol": {"warmups_per_round": data["warmups"], "timed_per_round": data["measurements"],
                     "rounds": data["rounds"], "calls_both_performance_per_shape": calls_per_shape,
                     "official_counts_public_hidden": contract["counts"]},
        "all_public_performance_calls_both": {
            "calls": public_calls,
            "h2d_payload_bytes": calls_per_shape * sum(r["h2d_payload_bytes"] for r in performance),
            "d2h_payload_bytes": calls_per_shape * sum(r["d2h_payload_bytes"] for r in performance),
        },
        "model": {
            "parameters": parameters,
            "units": "Bandwidth is decimal GB/s. Times are microseconds.",
            "assumptions": "Same per-direction bandwidths and per-chunk startup parameters in all cases. "
                           "Compute work is linear in rows/images; its full-shape value is illustrative. "
                           "All inputs are ready, buffers suffice, and no host staging/allocation, "
                           "submission, final synchronization overhead or contention is charged. "
                           "The last D2H completes before return in every modeled schedule.",
            "engines": "One compute engine. Shared copies serialize both directions with all H2Ds first. "
                       "Independent directional engines each run a FIFO. Chunks compute in input order. "
                       "Ratios compare serial and overlapped schedules for the same chunk sizes only.",
            "steady_state_equal_chunks": "For stage times H,C,D, the time per chunk approaches "
                                         "max(H+D,C) with one shared copy engine or max(H,C,D) "
                                         "with independent directional engines. Startup/drain and "
                                         "unequal tails are included in the finite schedules below.",
            "cuda_background": "https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/"
                               "#asynchronous-and-overlapping-transfers-with-computation",
        },
        "performance": performance,
        "correctness": [audit_case(case, False, args) for case in data["correctness"]],
    }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
