"""Execution surface for trusted adapters. Kept separate from independent acceptance."""
from pathlib import Path
import os
import platform
import sys
import time

import numpy as np
from common import (archive, ensure, item, module, policy, sample_names, sha, validate_item,
                    validate_output, write)


def setup(cfg, backend, device):
    info = {"device":device, "engine":backend, "python":platform.python_version(),
            "machine":platform.machine(), "numpy":np.__version__, "precision":"float32"}
    if cfg.get("repo"):
        sys.path.insert(1, cfg["repo"])
    if backend == "numpy":
        ensure(device == "cpu", "NO_NPU_SUPPORT_FOR_NUMPY")
        return None, info
    if device == "cpu":
        os.environ["TORCH_DEVICE_BACKEND_AUTOLOAD"] = "0"
    import torch
    torch.manual_seed(1024)
    torch.set_grad_enabled(False)
    torch.set_num_threads(cfg["threads"])
    info["torch"] = str(torch.__version__)
    if device.startswith("npu:"):
        import torch_npu
        ordinal = int(device.split(":")[1])
        ensure(torch.npu.is_available() and ordinal < torch.npu.device_count(), "NPU_UNAVAILABLE")
        torch.npu.set_device(ordinal)
        if cfg.get("npu_memory_fraction") is not None:
            torch.npu.set_per_process_memory_fraction(float(cfg["npu_memory_fraction"]),ordinal)
            info["allocator_fraction"]=cfg["npu_memory_fraction"]
        if cfg.get("min_free_mib") is not None:
            free,total=torch.npu.mem_get_info(ordinal)
            ensure(free>=cfg["min_free_mib"]*1048576,"INSUFFICIENT_DEVICE_MEMORY")
            info["minimum_free_mib"]=cfg["min_free_mib"]
        torch.npu.set_option({"ACL_PRECISION_MODE":"must_keep_origin_dtype"})
        torch.npu.conv.allow_hf32 = False
        torch.npu.matmul.allow_hf32 = False
        info.update(torch_npu=str(torch_npu.__version__), chip=str(torch.npu.get_device_name(ordinal)),
                    visible=os.environ.get("ASCEND_RT_VISIBLE_DEVICES"), hf32_conv=bool(torch.npu.conv.allow_hf32),
                    hf32_matmul=bool(torch.npu.matmul.allow_hf32), precision_mode="must_keep_origin_dtype")
        ensure(not info["hf32_conv"] and not info["hf32_matmul"], "HF32_ENABLED")
    else:
        ensure(device == "cpu", "unsupported target")
    a = torch.arange(4, dtype=torch.float32).to(device)
    ensure(str(a.device)==device and (a*a).cpu().tolist()==[0.,1.,4.,9.], "DEVICE_PROBE_FAILED")
    if cfg["recipe"] in ("yolop","lraspp"):
        import torchvision
        info["torchvision"]=str(torchvision.__version__)
    if cfg["recipe"]=="yolop":
        import cv2
        info["cv2"]=cv2.__version__
    return torch,info


def sync(torch, device):
    if device.startswith("npu:"):
        torch.npu.synchronize()


def prepared(adapter, cfg, path):
    x = adapter.preprocess(cfg, Path(path))
    ensure(type(x) is dict and x, "preprocess must return named arrays")
    for k,v in x.items():
        ensure(isinstance(k,str) and k.isidentifier() and k not in ("file","allow_pickle"), "invalid input key")
        ensure(isinstance(v,np.ndarray) and v.size and v.dtype.kind in "biuf"
               and bool(np.isfinite(v).all()), "invalid input or nonfinite value")
        ensure(v.dtype.kind != "f" or str(v.dtype)=="float32", "input must be float32")
    return {k:np.ascontiguousarray(v) for k,v in x.items()}


def save_inputs(cfg, adapter_path, root):
    if cfg.get("repo"):
        sys.path.insert(1, cfg["repo"])
    os.environ["TORCH_DEVICE_BACKEND_AUTOLOAD"]="0"
    adapter=module(adapter_path)
    rows=[]
    for i,path in enumerate(cfg["samples"]):
        data=prepared(adapter,cfg,path)
        f=root/f"{i:04d}.npz"
        np.savez(f,**data)
        z=archive(f)
        ensure(list(z)==list(data) and all(np.array_equal(v,z[k]) and z[k].dtype==v.dtype
                                          for k,v in data.items()), "input archive roundtrip")
        rows.append({"id":Path(path).name, "sha256":sha(f),
                     "fields":{k:[str(v.dtype),list(v.shape)] for k,v in z.items()}})
    write(root/"inputs.json", rows)


def leaves(obj,torch):
    if torch.is_tensor(obj):
        yield obj
    elif isinstance(obj,dict):
        for v in obj.values():
            yield from leaves(v,torch)
    elif isinstance(obj,(list,tuple)):
        for v in obj:
            yield from leaves(v,torch)


def observe(tensors,device,kind,allow_empty=False):
    values=list(tensors)
    ensure(values or allow_empty, "empty tensor observation: "+kind)
    devices=sorted({str(v.device) for v in values})
    ensure((not values and allow_empty) or devices==[device], "DEVICE_MISMATCH:"+kind+str(devices))
    ensure(all(not v.is_floating_point() or str(v.dtype)=="torch.float32" for v in values),
           "UNEXPECTED_COMPUTE_DTYPE:"+kind)
    return {"count":len(values),"devices":devices,
            "dtypes":sorted({str(v.dtype) for v in values})}


def to_host(v,torch):
    if torch.is_tensor(v):
        return v.detach().cpu()
    if isinstance(v,dict):
        return {k:to_host(w,torch) for k,w in v.items()}
    if isinstance(v,list):
        return [to_host(w,torch) for w in v]
    if isinstance(v,tuple):
        return tuple(to_host(w,torch) for w in v)
    return v


def snapshot(cfg,plan,adapter_path,inputs,root,mode):
    """Run CPU reference or actual candidate. No reference-output path is passed to the candidate."""
    reference=mode=="reference"
    device="cpu" if reference else cfg["target"]
    torch, info=setup(cfg,plan["engine"],device)
    adapter=module(adapter_path)
    t0=time.perf_counter()
    model=adapter.load(cfg)
    if torch:
        ensure(isinstance(model,torch.nn.Module), "adapter must load a torch module")
        model=model.float().eval().to(device)
        if hasattr(adapter,"configure"):
            adapter.configure(model,cfg,device)
        ensure(not model.training,"model must be eval")
        info["parameters"]=observe(model.parameters(),device,"parameters")
        info["buffers"]=observe(model.buffers(),device,"buffers",allow_empty=True)
    else:
        info["parameters"]=dict(count=1, devices=["cpu"],dtypes=["numpy"])
    sync(torch,device)
    load_ms=(time.perf_counter()-t0)*1000
    rows=[]
    warmups,repeat=(cfg["warmup"],cfg["repeat"]) if mode in ("formal","predict") else (0,1)
    cases=cfg["samples"]
    frozen=inputs is not None
    manifest=None if not frozen else __import__("common").read(inputs/"inputs.json")
    for i,path in enumerate(cases):
        name=Path(path).name
        if reference or mode=="predict":
            x=prepared(adapter,cfg,path)
        if frozen:
            f=inputs/f"{i:04d}.npz"
            ensure(name==manifest[i]["id"] and sha(f)==manifest[i]["sha256"], "SAMPLE_OR_ARCHIVE_CHANGED")
            x0=archive(f)
            if reference:
                ensure(list(x)==list(x0) and all(x[k].dtype==v.dtype and np.array_equal(x[k],v)
                                                  for k,v in x0.items()), "INPUT_DIFF:"+name)
            else:
                x=x0
        lat=[]; total=[]
        for index in range(warmups+repeat):
            sync(torch,device)
            start=time.perf_counter()
            if torch:
                bx={k:torch.from_numpy(v.copy()).to(device) for k,v in x.items()}
                seen=observe(bx.values(),device,"inputs")
            else:
                bx={k:v.copy() for k,v in x.items()}
                seen={"count":len(x),"devices":["cpu"],"dtypes":[str(v.dtype) for v in x.values()]}
            sync(torch,device)
            t=time.perf_counter()
            raw=model(bx["x"]) if list(bx)==["x"] else model(**bx)
            sync(torch,device)
            after=time.perf_counter()
            if torch:
                returned=observe(leaves(raw,torch),device,"outputs")
                host=to_host(raw,torch)
            else:
                returned={"count":1,"devices":["cpu"],"dtypes":["numpy"]}
                host=raw
            values=adapter.postprocess(cfg,host,Path(path),x)
            sync(torch,device)
            finish=time.perf_counter()
            validate_output(values,plan["outputs"])
            if index>=warmups:
                lat.append((after-t)*1000)
                total.append((finish-start)*1000)
                if len(lat)==1:
                    first={k:v.copy() for k,v in values.items()}
                else:
                    for key,v in values.items():
                        r=plan["outputs"][key]
                        ensure(v.shape==first[key].shape, "nonrepeatable shape:"+key)
                        if r["kind"]=="discrete":
                            ensure(np.array_equal(v,first[key]),"unstable decision:"+key)
                        else:
                            ensure(np.allclose(v,first[key],rtol=r["rtol"],atol=r["atol"]),
                                   "unstable score:"+key)
            del raw,host,bx
        f=root/f"{i:04d}.npz"
        np.savez(f,**first)
        validate_output(archive(f),plan["outputs"])
        rows.append(dict(id=name,sha256=sha(f),input=seen,output=returned,
                         forward_ms=lat,pipeline_ms=total))
    record=dict(schema=1,mode=mode,info=info,adapter_sha256=sha(adapter_path),
                complete=True,load_ms=load_ms,warmup_per_sample=warmups,repeat=repeat,
                synchronized=True,rows=rows)
    write(root/"run.json",record)
    return record


def probe(cfg,plan,root):
    torch,info=setup(cfg,plan["engine"],cfg["target"])
    if cfg["recipe"]=="yolop":
        from lib.models import get_net
        from lib.core.general import non_max_suppression
        ensure(callable(get_net) and callable(non_max_suppression),"repo entry not found")
    write(root/"ready.json", dict(ready=True,info=info))
