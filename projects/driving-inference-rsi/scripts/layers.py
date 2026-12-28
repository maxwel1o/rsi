"""Bounded intermediate tensor capture for independent local troubleshooting only."""
from pathlib import Path
import re
import numpy as np
from common import read,write,archive,sha,module,ensure
from runtime import setup,leaves,prepared,sync


def capture(req,out):
    cfg,plan,opt=req["cfg"],req["plan"],req["options"]
    ref=req["side"]=="reference"
    cfg=dict(cfg,role="reference" if ref else "selftest")
    device="cpu" if ref else cfg["target"]
    torch,info=setup(cfg,plan["engine"],device)
    adapter=module(req["adapter"])
    model=adapter.load(cfg).float().eval().to(device)
    if hasattr(adapter,"configure"):
        adapter.configure(model,cfg,device)
    index=opt["sample"]
    p=Path(cfg["samples"][index])
    root=Path(req["inputs"])
    f=root/f"{index:04d}.npz"
    binding=read(root/"inputs.json")[index]
    ensure(binding["id"]==p.name and binding["sha256"]==sha(f),"INPUT_CHANGED")
    x=archive(f)
    if ref:
        a=prepared(adapter,cfg,p)
        ensure(set(a)==set(x) and all(np.array_equal(x[k],v) and x[k].dtype==v.dtype
                                    for k,v in a.items()),"INPUT_DIFF: fix preprocessing before capture")
    tracks=[]
    calls={}
    limit=opt["limit_mb"]*1048576
    remaining=limit
    pattern=re.compile(opt["pattern"])
    def get_hook(name):
        def record(layer,inputs,outputs):
            nonlocal remaining
            call=calls.get(name,0)
            calls[name]=call+1
            for ordinal,val in enumerate(leaves(outputs,torch)):
                size=val.numel()*val.element_size()
                row=dict(layer=name,call=call,tensor=ordinal,device=str(val.device),
                         shape=list(val.shape),dtype=str(val.dtype),bytes=size)
                if size<=remaining and val.layout==torch.strided:
                    data=val.detach().cpu().numpy()
                    ensure(np.isfinite(data).all(),f"NONFINITE_LAYER:{name}")
                    row["file"]=f"tensor{len(tracks):06}.npy"
                    np.save(out/row["file"],data,allow_pickle=False)
                    remaining-=size
                tracks.append(row)
        return record
    handles=[]
    try:
        for name,layer in model.named_modules():
            if pattern.search(name or "<root>"):
                handles.append(layer.register_forward_hook(get_hook(name or "<root>")))
        ensure(handles,"no layers selected")
        args={k:torch.from_numpy(v.copy()).to(device) for k,v in x.items()}
        if list(args)==["x"]:
            model(args["x"])
        else:
            model(**args)
        sync(torch,device)
        write(out/"index.json",dict(side=req["side"],info=info,rows=tracks,bytes_saved=limit-remaining))
    finally:
        for h in handles:
            h.remove()
