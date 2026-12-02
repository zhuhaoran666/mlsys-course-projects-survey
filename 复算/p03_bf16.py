"""Public P3 residual-add -> LayerNorm, synthetic inputs, no PyTorch or GPU."""
import math
import struct


def f32(value):
    return struct.unpack(">f", struct.pack(">f", value))[0]


def bf16(value):
    """Round finite FP32 x to bfloat16 using round-to-nearest, ties-to-even."""
    bits = struct.unpack(">I", struct.pack(">f", value))[0]
    bits += 0x7fff + ((bits >> 16) & 1)
    return struct.unpack(">f", struct.pack(">I", bits & 0xffff0000))[0]


def evaluate(round_add, n=16, d=128):
    # The same row repeats N times. Each pair below repeats D/2 times.
    assert d % 2 == 0
    x = [bf16(0.5), bf16(0.5)]
    residual = [bf16(0), bf16(2**-9)]
    add = [f32(a + b) for a, b in zip(x, residual)]
    if round_add:
        add = [bf16(z) for z in add]
    # LayerNorm uses gamma=1, beta=0, population variance and epsilon 1e-5.
    mean = f32(sum(add) / 2)
    centered = [f32(z - mean) for z in add]
    variance = f32(sum(f32(z * z) for z in centered) / 2)
    inv_std = f32(1 / math.sqrt(f32(variance + f32(1e-5))))
    norm = [f32(z * inv_std) for z in centered]

    # Analytical LayerNorm VJP. Upstream grad is (-1,+1) repeated.
    dy = [-1.0, 1.0]
    mean_dy = sum(dy) / 2
    products = [f32(h * z) for h, z in zip(dy, norm)]
    mean_product = f32(sum(products) / 2)
    grad = [bf16(f32(inv_std * f32(h - mean_dy - f32(z * mean_product))))
            for h, z in zip(dy, norm)]
    return add, variance, {
        "out": [bf16(z) for z in norm],
        "dx": grad,
        "dr": grad,
        "dgamma": [bf16(n * p) for p in products],
        "dbeta": [bf16(n * h) for h in dy],
    }


def check(actual, reference):
    error = [abs(a - r) for a, r in zip(actual, reference)]
    maximum = max(error)
    elementwise_ok = all(e <= 0.02 + 0.02 * abs(r)
                         for e, r in zip(error, reference))
    ref_norm = math.sqrt(sum(r * r for r in reference))
    score = math.sqrt(sum(e * e for e in error)) / ref_norm if ref_norm else maximum
    return maximum, score, elementwise_ok, score <= 0.02


if __name__ == "__main__":
    # 0.501953125 is a tie between 0.5 (even) and 0.50390625 (odd).
    assert bf16(0.5 + 2**-9) == 0.5
    assert bf16(0.5 + 3 * 2**-9) == 0.5078125
    reference_add, reference_var, reference = evaluate(round_add=True)
    fused_add, fused_var, fused = evaluate(round_add=False)
    print(f"add {reference_add} vs {fused_add}; variance {reference_var} vs {fused_var}")
    print("tensor reference skip_cast max_abs rel_L2_or_zero_ref_max_abs elementwise_ok norm_ok")
    for name in reference:
        print(name, reference[name], fused[name], *check(fused[name], reference[name]))
