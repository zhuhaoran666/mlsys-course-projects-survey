"""5090 pilot: batched device computation, asynchronous copies and a ready CPU result."""
import torch
import torch.nn.functional as F


def run_pipeline(workload, inputs_cpu, params_device):
    weight, bias = params_device["weight"], params_device["bias"]
    family = workload["family"]
    shape = list(inputs_cpu.shape)
    if family == "matrix":
        shape[1] = weight.shape[1]
    elif family == "conv":
        shape[1] = weight.shape[0]
    on_cuda = weight.device.type == "cuda"
    output = torch.empty(shape, dtype=inputs_cpu.dtype, pin_memory=on_cuda)

    # Keep float intermediates bounded even for the largest legal matrix or norm.
    rows = len(inputs_cpu) if family == "conv" else 8192
    for start in range(0, len(inputs_cpu), rows):
        part = slice(start, start + rows)
        x = inputs_cpu[part].to(weight.device, non_blocking=on_cuda)
        if family == "matrix":
            if on_cuda:
                try:
                    product = torch.mm(x, weight, out_dtype=torch.float32)
                except TypeError:  # Older PyTorch versions lack out_dtype.
                    product = torch.mm(x.float(), weight.float())
            else:
                product = torch.mm(x.float(), weight.float())
            y = F.gelu(product + bias.float(), approximate="none")
        elif family == "conv":
            # Conv2d includes the bias in the accumulation before BF16 storage.
            padding = workload["kernel"] // 2
            y = F.relu(F.conv2d(x, weight, bias, padding=padding))
        else:
            x = x.float()
            normalized = F.layer_norm(x, (x.shape[-1],), weight.float(), bias.float(), 1e-5)
            y = F.silu(normalized) * x
        output[part].copy_(y.to(torch.bfloat16), non_blocking=on_cuda)
    if on_cuda:
        torch.cuda.current_stream(weight.device).synchronize()
    return output
