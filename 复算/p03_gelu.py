"""CPU ablations of the P3 public matmul -> bias -> GELU graph. Read JSON only."""
import argparse
import hashlib
import json
import platform
import zipfile
from pathlib import Path

import torch
import torch.nn.functional as F


VARIANTS = {
    "reference": (True, True, "none"),
    "tanh_only": (True, True, "tanh"),
    "skip_matmul_round": (False, True, "none"),
    "skip_both_rounds": (False, False, "none"),
}


def inputs_for(case):
    rng = torch.Generator().manual_seed(case["seed"])
    tensors = {}
    for key, spec in case["graph"]["inputs"].items():
        values = torch.rand(spec["shape"], generator=rng) * 2 - 1
        if spec["role"] == "weight":
            values = values / max(1, spec["shape"][0])**.5
        tensors[key] = values.bfloat16()
    n = tensors["x"].shape[0]
    channels = tensors["b"].shape[0]
    rng.manual_seed(case["seed"] + 991)
    return tensors, torch.randn((n, channels), generator=rng).bfloat16()


def evaluate(tensors, upstream, variant):
    round_matmul, round_bias, approximation = VARIANTS[variant]
    x, w, b = [tensors[k].detach().requires_grad_() for k in ("x", "w", "b")]
    product = x.float() @ w.float()
    if round_matmul:
        product = product.bfloat16().float()
    preact = product + b.float()
    if round_bias:
        preact = preact.bfloat16().float()
    y = F.gelu(preact, approximate=approximation).bfloat16()
    grads = torch.autograd.grad(y, (x, w, b), upstream)
    return (y.detach(), *grads)


def diagnostics(a, r):
    dtype_shape_pass = a.dtype == r.dtype and a.shape == r.shape
    finite = bool(torch.isfinite(a).all())
    assert dtype_shape_pass and finite
    error = a.float() - r.float()
    abs_error = error.abs()
    nviol = (abs_error > .02 + .02 * r.float().abs()).sum().item()
    ref_norm = torch.linalg.vector_norm(r.float()).item()
    maximum = abs_error.max().item()
    score = torch.linalg.vector_norm(error).item() / ref_norm if ref_norm else maximum
    return {"passed": nviol == 0 and score <= .02, "dtype_shape_pass": dtype_shape_pass,
            "finite": finite, "elements": a.numel(), "element_violations": nviol,
            "max_abs": maximum, "norm_score": score, "zero_reference": not ref_norm,
            "relative_or_zero_pass": score <= .02}


def main(archive_path):
    with zipfile.ZipFile(archive_path) as archive:
        case_data = json.loads(archive.read("p03/cases.json"))
    cases = [case for case in case_data["correctness"] if case["graph_id"] == "matmul_gelu"]
    assert len(cases) == 9
    torch.set_num_threads(1)
    print(json.dumps({"platform": platform.platform(), "python": platform.python_version(),
                      "torch": str(torch.__version__), "device": "cpu", "intraop_threads": 1,
                      "zip_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
                      "variants": VARIANTS, "atol": .02, "rtol": .02, "relative_l2": .02}))
    for case in cases:
        assert [node["op"] for node in case["graph"]["nodes"]] == ["matmul", "bias", "GELU"]
        assert case["graph"]["GELU"] == "erf"
        inputs, upstream = inputs_for(case)
        reference = evaluate(inputs, upstream, "reference")
        for variant in VARIANTS:
            if variant == "reference":
                continue
            actual = evaluate(inputs, upstream, variant)
            metrics = {name: diagnostics(a, r) for name, a, r in
                       zip(("y", "dx", "dw", "db"), actual, reference)}
            print(json.dumps({"id": case["id"], "seed": case["seed"],
                              "x_shape": list(inputs["x"].shape), "variant": variant,
                              "passed": all(m["passed"] for m in metrics.values()),
                              "metrics": metrics}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    main(parser.parse_args().archive)
