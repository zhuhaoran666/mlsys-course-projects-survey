"""Candidate operators and workload policies for the P4 empirical search."""
import functools
import math
import statistics
import torch
import torch.nn.functional as F

try:
    import triton
    import triton.language as tl
except ImportError:
    triton = None

if triton is not None:
    @triton.jit
    def _norm(X, W, B, Y, ROWS, D: tl.constexpr, GROUP: tl.constexpr):
        row = tl.program_id(0) * GROUP + tl.arange(0, GROUP)
        col = tl.arange(0, D)
        off = row[:, None] * D + col[None, :]
        x = tl.load(X + off, mask=row[:, None] < ROWS, other=0).to(tl.float32)
        centered = x - tl.sum(x, axis=1)[:, None] / D
        var = tl.sum(centered * centered, axis=1) / D
        z = centered * tl.rsqrt(var + 1e-5)[:, None]
        z = z * tl.load(W + col)[None, :].to(tl.float32) + tl.load(B + col)[None, :].to(tl.float32)
        tl.store(Y + off, z * tl.sigmoid(z) * x, mask=row[:, None] < ROWS)

    @triton.jit
    def _mat(X, W, B, Y, M, K: tl.constexpr, N: tl.constexpr,
             BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
        row = tl.program_id(0) * BM + tl.arange(0, BM)
        col = tl.program_id(1) * BN + tl.arange(0, BN)
        k = tl.arange(0, BK)
        acc = tl.full((BM, BN), 0, tl.float32)
        for base in range(0, K, BK):
            a = tl.load(X + row[:, None] * K + base + k[None, :], mask=row[:, None] < M, other=0.)
            w = tl.load(W + (base + k[:, None]) * N + col[None, :])
            acc = tl.dot(a, w, acc, input_precision="ieee", out_dtype=tl.float32)
        t = acc + tl.load(B + col).to(tl.float32)[None, :]
        y = 0.5 * t * (1.0 + tl.erf(t * 0.7071067811865476))
        tl.store(Y + row[:, None] * N + col[None, :], y, mask=row[:, None] < M)


def strict_precision():
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction = False


@functools.lru_cache(maxsize=4)
def lanes(device):
    return (torch.cuda.Stream(device=device), torch.cuda.Stream(device=device))


def choices(work):
    family = work["family"]
    if family == "conv":
        # Only include distinct computations for this batch size.
        names = ["reference", "eager8192", "page4096", "channelslast"]
        if work["B"] >= 2:
            names += ["convsplit", "convstream"]
        return names
    names = ["reference", "eager2048", "eager8192", "page4096", "stream2048", "stage4096",
             "fused8192", "fusedgroup"]
    return names


def calculate(x, params, work, variant):
    weight, bias = params["weight"], params["bias"]
    family = work["family"]
    if variant.startswith("fused"):
        if triton is None:
            raise RuntimeError("Triton is unavailable")
        rows, width = x.shape
        if family == "norm":
            group = 4 if variant == "fusedgroup" else 1
            output = torch.empty_like(x)
            _norm[(triton.cdiv(rows, group),)](x, weight, bias, output, rows, width, group, num_warps=4)
        else:
            n = weight.shape[1]
            bm = 64 if variant == "fusedgroup" else 32
            output = torch.empty((rows, n), dtype=x.dtype, device=x.device)
            _mat[(triton.cdiv(rows, bm), n // 64)](x, weight, bias, output, rows, width, n,
                                                  bm, 64, 32, num_warps=4)
        return output
    if family == "conv":
        if variant == "channelslast":
            x = x.contiguous(memory_format=torch.channels_last)
            weight = weight.contiguous(memory_format=torch.channels_last)
        return F.relu(F.conv2d(x, weight, bias, padding=work["kernel"] // 2))
    if family == "matrix":
        try:
            product = torch.mm(x, weight, out_dtype=torch.float32)
        except TypeError:
            product = torch.mm(x.float(), weight.float())
        return F.gelu(product + bias.float(), approximate="none").to(torch.bfloat16)
    x32 = x.float()
    z = F.layer_norm(x32, (x.shape[-1],), weight.float(), bias.float(), 1e-5)
    return (F.silu(z) * x32).to(torch.bfloat16)


def pipeline(variant, work, inputs_cpu, params_device):
    if variant == "reference":
        return reference_pipeline(work, inputs_cpu, params_device)
    device = params_device["weight"].device
    family = work["family"]
    shape = list(inputs_cpu.shape)
    if family == "matrix":
        shape[-1] = work["N"]
    if family == "conv":
        shape[1] = work["Cout"]
    pinned = variant != "page4096"
    output = torch.empty(shape, dtype=torch.bfloat16, device="cpu", pin_memory=pinned)
    staging = inputs_cpu.pin_memory() if variant == "stage4096" else inputs_cpu
    parallel = variant in ("stage4096", "stream2048", "convstream")
    current = torch.cuda.current_stream(device)
    streams = lanes(device) if parallel else (current,)
    if parallel:
        for stream in streams:
            stream.wait_stream(current)
    if family == "conv":
        tile = max(1, (len(staging) + 1) // 2) if variant in ("convsplit","convstream") else len(staging)
    elif variant in ("eager2048","stream2048"):
        tile = 2048
    elif variant in ("page4096","stage4096"):
        tile = 4096
    else:
        tile = 8192
    for ordinal, start in enumerate(range(0, len(staging), tile)):
        part = slice(start, start + tile)
        stream = streams[ordinal % len(streams)]
        with torch.cuda.stream(stream):
            x = staging[part].to(device, non_blocking=True)
            y = calculate(x, params_device, work, variant)
            output[part].copy_(y, non_blocking=pinned)
    for stream in streams:
        stream.synchronize()
    return output


def shape_features(w):
    if w["family"] == "matrix":
        values = [w[k] for k in ("M","K","N")]
    elif w["family"] == "norm":
        values = [w["M"], w["D"]]
    else:
        values = [w[k] for k in ("B","Cin","Cout","H","W","kernel")]
    return [math.log2(n) for n in values]


def select(policy, w):
    family = w["family"]
    names = [n for n in choices(w) if n in policy["ranking"][family]]
    global_name = next(n for n in policy["ranking"][family] if n in names)
    k = policy["neighbors"][family]
    samples = policy["examples"][family]
    if not k or len(samples) < k:
        return global_name
    point = shape_features(w)
    nearest = sorted(samples, key=lambda r: sum((a-b)**2 for a,b in zip(point,r[0])))[:k]
    scores = {}
    for name in names:
        values = [r[1].get(name) for r in nearest]
        if any(v is None for v in values):
            continue
        scores[name] = statistics.mean(values)
    return max(scores, key=scores.get) if scores else global_name
