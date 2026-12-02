"""Check P04 public convolutions when two tiles meet halfway down each image.

python -B p04_halo.py /path/to/p04-public.zip > p04_halo.json
"""

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
from zipfile import ZipFile

import torch
import torch.nn.functional as F


def tiled_convolution(inputs, params, kernel, include_neighbors):
    """Compute each image separately, matching the reference's batch size of one."""
    height = inputs.shape[2]
    padding = kernel // 2
    radius = padding if include_neighbors else 0
    ranges = [(0, height // 2), (height // 2, height)]
    weight = params["weight"].float()
    bias = params["bias"].float()
    images = []
    for sample in inputs.split(1):
        tiles = []
        for first, stop in ranges:
            read_start = max(0, first - radius)
            read_end = min(height, stop + radius)
            tile = sample[:, :, read_start:read_end, :].float()
            values = F.relu(F.conv2d(tile, weight, bias, padding=padding))
            # Only the owned output rows survive. Any padded halo-edge outputs are discarded.
            tiles.append(values[:, :, first - read_start:stop - read_start, :].bfloat16())
        images.append(torch.cat(tiles, dim=2))
    return torch.cat(images, dim=0)


def compare(actual, expected, official_close):
    assert actual.shape == expected.shape and actual.dtype == expected.dtype == torch.bfloat16
    assert torch.isfinite(actual).all() and torch.isfinite(expected).all()
    reference = expected.float()
    delta = actual.float() - reference
    violations = delta.abs() > 0.02 + 0.02 * reference.abs()
    counts = violations.sum(dim=(0, 1, 3)).tolist()
    reference_norm = float(torch.linalg.vector_norm(reference))
    relative_l2 = (float(torch.linalg.vector_norm(delta)) / reference_norm
                   if reference_norm else float(delta.abs().max()))
    passed = official_close(actual, expected)
    assert passed == (not any(counts) and relative_l2 <= 0.02)
    return {
        "violating_elements": sum(counts),
        "violations_per_output_row": {str(row): count for row, count in enumerate(counts) if count},
        "unequal_bf16_elements": int(delta.count_nonzero()),
        "max_absolute_error": float(delta.abs().max()),
        "relative_l2": relative_l2,
        "relative_l2_passed": relative_l2 <= 0.02,
        "official_cpu_close": passed,
    }


def evaluate(case, reference, official_close):
    workload = case["workload"]
    inputs, params = reference.make_inputs(case, "cpu")
    expected = reference.run_pipeline(workload, inputs, params)
    kernel = workload["kernel"]
    independent = tiled_convolution(inputs, params, kernel, include_neighbors=False)
    halo = tiled_convolution(inputs, params, kernel, include_neighbors=True)
    batch, channels, height, width = inputs.shape
    row_bytes = channels * width * inputs.element_size()
    duplicate_bytes = 2 * (kernel // 2) * batch * row_bytes
    return {
        "id": case["id"],
        "seed": case["seed"],
        "workload": workload,
        "input_shape_nchw": list(inputs.shape),
        "output_shape_nchw": list(expected.shape),
        "output_elements": expected.numel(),
        "height_split": height // 2,
        "zero_padding_at_seam": compare(independent, expected, official_close),
        "real_neighbors_at_seam": compare(halo, expected, official_close),
        "bf16_input_payload_bytes": inputs.numel() * inputs.element_size(),
        "duplicate_input_bytes_across_both_tiles_per_image": duplicate_bytes // batch,
        "duplicate_input_bytes_across_both_tiles_all_images": duplicate_bytes,
        "tiled_halo_input_payload_bytes_all_images": inputs.numel() * inputs.element_size() + duplicate_bytes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Official P04 public ZIP")
    archive = parser.parse_args().archive.resolve()
    with ZipFile(archive) as package:
        cases = json.loads(package.read("p04/cases.json"))["correctness"]
    # zipimport loads exactly the distributed generator, full-image baseline, and checker.
    sys.path.insert(0, str(archive / "p04"))
    import reference
    from check import close

    torch.set_num_threads(1)
    with torch.inference_mode():
        results = [evaluate(c, reference, close) for c in cases if c["workload"]["family"] == "conv"]
    print(json.dumps({
        "scope": "Independent CPU mathematical check of height tiling on all public P04 convolution cases.",
        "source": "https://mlsys.github.io/projects/downloads/p04-public.zip",
        "source_zip_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "environment": {"torch": str(torch.__version__), "device": "cpu",
                        "python": platform.python_version(), "platform": platform.platform(),
                        "torch_cpu_threads": torch.get_num_threads()},
        "reference": "Public make_inputs and run_pipeline, CPU FP32 convolution and ReLU, BF16 storage.",
        "thresholds": {"elementwise_failure": "abs(actual-ref) > 0.02 + 0.02*abs(ref)",
                       "tensor_failure": "norm(actual-ref)/norm(ref) > 0.02; max absolute error if ref norm is zero"},
        "rows": "Zero-based output height; counts sum over batch, output channels and width.",
        "payload": "Analytical BF16 input bytes assuming each tile independently transfers its entire input, "
                   "with both overlap rows counted across the two tiles. Outputs are cropped to owned rows. "
                   "Reuse on the device can avoid resending overlap. No accelerator transfers or timing measured.",
        "results": results,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
