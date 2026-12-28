"""Self-contained CPU exercise. Not a pretrained driving model."""
from pathlib import Path
import numpy as np
from common import continuous, discrete


def describe():
    return dict(schema=1,name="道路像素线性分类器 · 合成演练",engine="numpy",layout_in="H,W,C",
                outputs={"scores":continuous("H,W,C",1e-5,1e-5),"mask":discrete("H,W","uint8")},
                basis="Synthetic RGB road/sky/vegetation pixels. Strict label equality, FP32 scores.")


def preprocess(cfg,path):
    return {"x":np.load(path,allow_pickle=False).astype(np.float32)/np.float32(255)}


def load(cfg):
    with np.load(cfg["weights"],allow_pickle=False) as w:
        kernel,bias=w["kernel"],w["bias"]
    if cfg.get("role")=="reference":
        return lambda x: np.einsum("hwc,ck->hwk",x,kernel)+bias
    return lambda x: x@kernel+bias


def postprocess(cfg,raw,path,x):
    return dict(scores=raw,mask=raw.argmax(-1).astype("uint8"))


def create(dest):
    dest=Path(dest)
    for sub in ("samples","labels"):
        (dest/sub).mkdir(parents=True,exist_ok=False)
    rng=np.random.default_rng(1024)
    rgb=np.array([[91,97,101],[153,204,244],[43,141,63]],dtype="float32")
    centers=np.stack([rng.normal(c,5,(200,3)).mean(0) for c in rgb]).astype("float32")/255
    np.savez(dest/"linear.npz",kernel=2*centers.T,bias=-(centers**2).sum(1))
    y,x=np.indices((48,64))
    for k in range(4):
        label=np.where(y<17,1,np.where(abs(x-30-k)<(y-11)*.83,0,2)).astype("uint8")
        color=np.clip(rgb[label]+rng.normal(0,4,(48,64,3)),0,255).astype("uint8")
        np.save(dest/"samples"/f"frame{k}.npy",color)
        np.save(dest/"labels"/f"frame{k}.npy",label)
