"""Independent CPU residual-LayerNorm cast ablation; reads only JSON from ZIP."""
import argparse
import json
import platform
import zipfile
from pathlib import Path

import torch
import torch.nn.functional as F


def public_inputs(case):
    rng = torch.Generator().manual_seed(case["seed"])
    inputs = {}
    for name, spec in case["graph"]["inputs"].items():
        value = torch.rand(spec["shape"], generator=rng) * 2 - 1
        if spec["role"] == "scale":
            value = 1 + value * .1
        inputs[name] = value.bfloat16()
    shape = inputs["x"].shape
    upstream = torch.randn(shape, generator=rng.manual_seed(case["seed"] + 991)).bfloat16()
    return inputs, upstream


def synthetic_inputs():
    n, d = 16, 128
    inputs = {
        "x": torch.full((n, d), .5),
        "r": torch.tensor([0, 2**-9]).repeat(n, d // 2),
        "ln_weight": torch.ones(d),
        "ln_bias": torch.zeros(d),
    }
    upstream = torch.tensor([-1.0, 1.0]).repeat(n, d // 2).bfloat16()
    return {key: value.bfloat16() for key, value in inputs.items()}, upstream


def run(inputs, upstream, round_add):
    x, residual, gamma, beta = [inputs[key].detach().requires_grad_() for key in
                                ("x", "r", "ln_weight", "ln_bias")]
    total = x.float() + residual.float()
    if round_add:
        total = total.bfloat16().float()
    result = F.layer_norm(total, (x.shape[-1],), gamma.float(), beta.float(), 1e-5).bfloat16()
    return (result, *torch.autograd.grad(result, (x, residual, gamma, beta), upstream))


def compare(name, actual, reference):
    assert reference.dtype == actual.dtype == torch.bfloat16 and actual.shape == reference.shape
    diff = (actual.float() - reference.float()).detach()
    bound = .02 + .02 * reference.float().abs()
    ref_norm = reference.float().norm().item()
    max_abs = diff.abs().max().item()
    score = diff.norm().item() / ref_norm if ref_norm else max_abs
    violations = (diff.abs() > bound).sum().item()
    return dict(name=name, max_abs=max_abs, relative_l2_or_zero_ref_max=score,
                elementwise_violations=violations, passed=violations == 0 and score <= .02)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    with zipfile.ZipFile(args.archive) as archive:
        cases = json.loads(archive.read("p03/cases.json"))["correctness"]
    torch.set_num_threads(1)
    print(json.dumps({"torch": str(torch.__version__), "platform": platform.platform(),
                      "python": platform.python_version(), "device": "cpu", "threads": 1}))
    inputs_to_run = [("synthetic", synthetic_inputs())]
    inputs_to_run += [(case["id"], public_inputs(case)) for case in cases
                      if case["graph_id"] == "residual_ln"]
    for case_id, (inputs, upstream) in inputs_to_run:
        ref = run(inputs, upstream, True)
        candidate = run(inputs, upstream, False)
        names = ("out", "dx", "dr", "dgamma", "dbeta")
        stats = [compare(name, a, b) for name, a, b in zip(names, candidate, ref)]
        print(json.dumps(dict(id=case_id, passed=all(s["passed"] for s in stats), tensors=stats)))
