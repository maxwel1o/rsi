"""Trusted single-input TorchScript with one floating, batched output."""
from common import continuous, ensure
import numpy as np


def describe():
    return dict(schema=1,name="TorchScript · single tensor",engine="torch",layout_in="fixed by npy",
                outputs={"values":continuous("N,F",1e-4,1e-4)},
                basis="One finite FP32 tensor per NPY, one floating N×F output. No application metric.")


def preprocess(cfg,path):
    x=np.load(path,allow_pickle=False)
    ensure(isinstance(x,np.ndarray) and x.dtype==np.float32 and x.ndim>=1, "expected FP32 npy")
    return {"x":x}


def load(cfg):
    import torch
    return torch.jit.load(cfg["weights"],map_location="cpu")


def postprocess(cfg,raw,path,x):
    return {"values":raw.numpy()}
