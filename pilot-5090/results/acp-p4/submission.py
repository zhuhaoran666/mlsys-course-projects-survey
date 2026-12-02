import torch
import torch.nn.functional as F
def matmul_fp32(x, weight):
    try:
        return torch.mm(x, weight, out_dtype=torch.float32)
    except TypeError:
        return torch.mm(x.float(), weight.float())

def pipeline_0(workload, inputs_cpu, params_device):
    weight, bias = params_device['weight'], params_device['bias']
    family=workload['family']
    output_shape=list(inputs_cpu.shape)
    if family=='matrix': output_shape[-1]=workload['N']
    elif family=='conv': output_shape[1]=workload['Cout']
    output=torch.empty(output_shape,dtype=torch.bfloat16,device='cpu')
    # Bound FP32 temporaries for the largest published shapes. No overlap is used.
    block=1 if family=='conv' else 4096
    for offset in range(0,len(inputs_cpu),block):
        x=inputs_cpu[offset:offset+block].to(weight.device).float()
        if family=='matrix': y=F.gelu(x @ weight.float()+bias.float(),approximate='none')
        elif family=='conv': y=F.relu(F.conv2d(x,weight.float(),bias.float(),padding=workload['kernel']//2))
        else: y=F.silu(F.layer_norm(x,(x.shape[-1],),weight.float(),bias.float(),1e-5))*x
        output[offset:offset+block].copy_(y.to(torch.bfloat16).cpu())
    return output

def pipeline_2048(workload, inputs_cpu, params_device):
    weight, bias = params_device['weight'], params_device['bias']
    family=workload['family']
    output_shape=list(inputs_cpu.shape)
    if family=='matrix': output_shape[-1]=workload['N']
    elif family=='conv': output_shape[1]=workload['Cout']
    output=torch.empty(output_shape,dtype=torch.bfloat16,device='cpu', pin_memory=True)
    # Bound FP32 temporaries for the largest published shapes. No overlap is used.
    block=len(inputs_cpu) if family=='conv' else 2048
    for offset in range(0,len(inputs_cpu),block):
        x=inputs_cpu[offset:offset+block].to(weight.device, non_blocking=True)
        if family=='matrix': y=F.gelu(matmul_fp32(x, weight)+bias.float(),approximate='none')
        elif family=='conv': y=F.relu(F.conv2d(x,weight,bias,padding=workload['kernel']//2))
        else: y=F.silu(F.layer_norm(x.float(),(x.shape[-1],),weight.float(),bias.float(),1e-5))*x
        output[offset:offset+block].copy_(y.to(torch.bfloat16), non_blocking=True)
    torch.cuda.current_stream(weight.device).synchronize()
    return output

def pipeline_8192(workload, inputs_cpu, params_device):
    weight, bias = params_device['weight'], params_device['bias']
    family=workload['family']
    output_shape=list(inputs_cpu.shape)
    if family=='matrix': output_shape[-1]=workload['N']
    elif family=='conv': output_shape[1]=workload['Cout']
    output=torch.empty(output_shape,dtype=torch.bfloat16,device='cpu', pin_memory=True)
    # Bound FP32 temporaries for the largest published shapes. No overlap is used.
    block=len(inputs_cpu) if family=='conv' else 8192
    for offset in range(0,len(inputs_cpu),block):
        x=inputs_cpu[offset:offset+block].to(weight.device, non_blocking=True)
        if family=='matrix': y=F.gelu(matmul_fp32(x, weight)+bias.float(),approximate='none')
        elif family=='conv': y=F.relu(F.conv2d(x,weight,bias,padding=workload['kernel']//2))
        else: y=F.silu(F.layer_norm(x.float(),(x.shape[-1],),weight.float(),bias.float(),1e-5))*x
        output[offset:offset+block].copy_(y.to(torch.bfloat16), non_blocking=True)
    torch.cuda.current_stream(weight.device).synchronize()
    return output

def run_pipeline(workload, inputs_cpu, params_device):
    return {'matrix': pipeline_8192, 'conv': pipeline_8192, 'norm': pipeline_8192}[workload['family']](workload, inputs_cpu, params_device)
