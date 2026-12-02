"""CPU FP32 prefix-decay witness for the course's 1024-token KDA domain."""

import json
import math

import torch


def witness():
    log_prefix = torch.full((1024,), -0.1, dtype=torch.float32).cumsum(0)
    decay = log_prefix.exp()
    inverse = decay.reciprocal()
    first_overflow = (~inverse.isfinite()).nonzero()[0].item()
    earlier, later = 1001, 1024  # Token numbers start at one.
    j, i = earlier - 1, later - 1
    product = decay[i] * inverse[j]
    return {
        "torch_version": str(torch.__version__),
        "device": str(decay.device),
        "gate": -0.1,
        "first_token_with_infinite_inverse": first_overflow + 1,
        "comparison_token_numbers": [earlier, later],
        "fp64_direct_math": math.exp(-0.1 * (later - earlier)),
        "fp32_log_difference": (log_prefix[i] - log_prefix[j]).exp().item(),
        "fp32_direct_prefix_division": (decay[i] / decay[j]).item(),
        "fp32_prefix_times_inverse_is_finite": bool(product.isfinite()),
        "last_fp32_prefix_decay": decay[-1].item(),
    }


if __name__ == "__main__":
    print(json.dumps(witness(), indent=2, allow_nan=False))
