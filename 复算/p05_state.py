"""CPU reproduction of P05 state updates, chunk composition, and split continuity.

python -B p05_state.py /path/to/p05-public.zip > p05_state.json
"""

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
from zipfile import ZipFile

import torch


def normalize(x):
    x = x.float()
    inv_norm = (x.square().sum(dim=-1, keepdim=True) + 1e-6).rsqrt()
    return (x * inv_norm).bfloat16().float()


def read_rows(x, matrix):
    return (x.unsqueeze(-2) @ matrix).squeeze(-2)


def start_state(q, initial):
    if initial is None:
        batch, _, heads, width = q.shape
        return q.new_zeros(batch, heads, width, width)
    return initial


def recurrent(q, k, v, g, beta, initial, *, column_decay=False, double_scale=False,
              reset_every=None):
    q = normalize(q) / (64 if double_scale else 8)
    k = normalize(k)
    state = start_state(q, initial)
    out = []
    for t in range(q.shape[1]):
        if reset_every and t and t % reset_every == 0:
            state = torch.zeros_like(state)
        decay = g[:, t].exp().unsqueeze(-2 if column_decay else -1)
        decayed = decay * state
        key = k[:, t]
        residual = v[:, t].float() - read_rows(key, decayed)
        gain = (beta[:, t, :, None] * key).unsqueeze(-1)
        state = decayed + gain * residual.unsqueeze(-2)
        out.append(read_rows(q[:, t], state).bfloat16())
    return torch.stack(out, dim=1), state


def summarize_chunk(q, k, v, g, beta, identity):
    """Build the local map S_end = A S_start + B and projected token prefixes."""
    a, b = identity, torch.zeros_like(identity)
    reads_a, reads_b = [], []
    for t in range(q.shape[1]):
        key = k[:, t]
        gain = (beta[:, t, :, None] * key).unsqueeze(-1)
        decay = g[:, t].exp().unsqueeze(-1)
        da, db = decay * a, decay * b
        # A_t = (I - beta k k^T) diag(exp(g)); B_t = beta k v^T.
        # Multiplying their rank-one terms in factored form avoids dense token products.
        a = da - gain * read_rows(key, da).unsqueeze(-2)
        b = db + gain * (v[:, t].float() - read_rows(key, db)).unsqueeze(-2)
        reads_a.append(read_rows(q[:, t], a))
        reads_b.append(read_rows(q[:, t], b))
    return a, b, torch.stack(reads_a, dim=1), torch.stack(reads_b, dim=1)


def chunked(q, k, v, g, beta, initial, *, size, reverse_maps=False):
    q, k = normalize(q) / 8, normalize(k)
    start = start_state(q, initial)
    identity = torch.eye(q.shape[-1], dtype=q.dtype, device=q.device).expand_as(start)
    prefix_a, prefix_b = identity, torch.zeros_like(start)
    state, out = start, []
    for first in range(0, q.shape[1], size):
        span = slice(first, first + size)
        local_a, local_b, reads_a, reads_b = summarize_chunk(
            q[:, span], k[:, span], v[:, span], g[:, span], beta[:, span], identity)
        # Project every local prefix on the incoming state before composing this chunk.
        out.append((read_rows(reads_a, state[:, None]) + reads_b).bfloat16())
        if reverse_maps:
            prefix_a, prefix_b = prefix_a @ local_a, prefix_a @ local_b + prefix_b
        else:
            prefix_a, prefix_b = local_a @ prefix_a, local_a @ prefix_b + local_b
        state = prefix_a @ start + prefix_b
    return torch.cat(out, dim=1), state


def split_run(forward, inputs, cut):
    args, initial = inputs[:5], inputs[-1]
    first, mid_state = forward(*(x[:, :cut] for x in args), initial)
    last, final_state = forward(*(x[:, cut:] for x in args), mid_state)
    return torch.cat((first, last), dim=1), final_state


def measure(actual, expected, official_close):
    reference = expected.float()
    delta = actual.float() - reference
    absolute = delta.abs()
    max_abs = absolute.max().item()
    reference_norm = torch.linalg.vector_norm(reference).item()
    relative = torch.linalg.vector_norm(delta).item() / reference_norm if reference_norm else max_abs
    violations = (absolute > 0.02 + 0.02 * reference.abs()).sum().item()
    return {"pass": official_close(actual, expected), "max_abs": max_abs, "relative_l2": relative,
            "elementwise_violations": violations}


def compare_pair(pair, expected, official_close):
    return {name: measure(value, truth, official_close)
            for name, value, truth in zip(("output", "state"), pair, expected, strict=True)}


def evaluate(case, reference, official_close, *, public):
    inputs = reference.make_inputs(case, "cpu")
    expected = reference.forward(*inputs)

    def compare(pair):
        return compare_pair(pair, expected, official_close)

    def chunk64(*args):
        return chunked(*args, size=64)

    results = {"independent_recurrence": compare(recurrent(*inputs)),
               "affine_chunk64": compare(chunk64(*inputs)),
               "column_decay": compare(recurrent(*inputs, column_decay=True)),
               "reset_after_each_64_tokens": compare(recurrent(*inputs, reset_every=64)),
               "double_query_scale": compare(recurrent(*inputs, double_scale=True))}
    if public:
        results["affine_chunk16"] = compare(chunked(*inputs, size=16))
        results["reverse_chunk64_maps"] = compare(chunked(*inputs, size=64, reverse_maps=True))
        cut = {64: 31, 65: 64, 128: 63, 257: 129}[case["shape"][1]]
        split = split_run(chunk64, inputs, cut)
        results["split_chunk64_vs_reference_whole"] = compare(split)
        results["split_chunk64_vs_reference_split"] = compare_pair(
            split, split_run(reference.forward, inputs, cut), official_close)
    else:
        cut = None
    return {"case": case, "split_at": cut, "comparisons": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="P05 public ZIP")
    archive = parser.parse_args().archive.resolve()
    with ZipFile(archive) as package:
        public = json.loads(package.read("p05/cases.json"))["correctness"]
    sys.path.insert(0, str(archive / "p05"))
    import reference
    from check import close

    seed_case = next(c for c in public if c["id"] == "public-1-2")
    local = [dict(seed_case, id="local-" + mode, mode=mode) for mode in
             ("zero_q", "zero_k", "near_zero", "beta_zero", "beta_one", "gate_zero", "gate_low")]
    local.append(dict(seed_case, id="local-one-token", shape=[1, 1, 1]))
    torch.set_num_threads(1)
    with torch.inference_mode():
        rows = [evaluate(c, reference, close, public=True) for c in public]
        boundary_rows = [evaluate(c, reference, close, public=False) for c in local]
    print(json.dumps({
        "scope": "Mathematical CPU checks only, no Ascend timing. All public correctness inputs. "
                 "Additional local boundary probes use the public generator. Hidden inputs unavailable.",
        "source": "https://mlsys.github.io/projects/downloads/p05-public.zip",
        "source_zip_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "environment": {"torch": str(torch.__version__), "python": platform.python_version(),
                        "platform": platform.platform(), "device": "cpu", "torch_cpu_threads": 1},
        "comparison": "Public reference.make_inputs and reference.forward, public check.close on output "
                      "and final state independently. Finite matching dtype/shape; each absolute error "
                      "<= 0.02 + 0.02*abs(ref); relative L2 <= 0.02, or max_abs when reference norm is zero.",
        "maps": "A_t = (I-beta*k*k^T) diag(exp(g)), B_t = beta*k*v^T. Earlier map (A1,B1) "
                "followed by (A2,B2) gives (A2@A1,A2@B1+B2). The reverse control flips those two maps.",
        "reset": "The first chunk honors the provided initial state. Later chunks start from zero.",
        "public_cases": rows,
        "local_boundary_cases": boundary_rows,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
