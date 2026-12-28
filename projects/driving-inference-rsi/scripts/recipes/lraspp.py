"""TorchVision LR-ASPP MobileNetV3 Large, COCO-with-VOC labels. Frozen FP32 plan."""
import numpy as np
from common import continuous, discrete, ensure


def describe():
    return dict(schema=1, name="LR-ASPP MobileNetV3 Large", engine="torch", layout_in="N,C,H,W",
                outputs={"logits":continuous("N,C,H,W",1e-4,1e-4), "mask":discrete("H,W","uint8")},
                basis="TorchVision inference transform and 21-category score map. Local engineering "
                      "comparison at FP32; require exact argmax labels. No dataset quality claim.")


def preprocess(cfg,path):
    from PIL import Image
    from torchvision.models.segmentation import LRASPP_MobileNet_V3_Large_Weights as Weights
    with Image.open(path) as image:
        x=Weights.COCO_WITH_VOC_LABELS_V1.transforms()(image.convert("RGB"))
    return {"x": x.unsqueeze(0).numpy()}


def load(cfg):
    import torch
    from torchvision.models.segmentation import lraspp_mobilenet_v3_large
    model=lraspp_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=21)
    model.load_state_dict(torch.load(cfg["weights"],map_location="cpu",weights_only=True),strict=True)
    return model


def postprocess(cfg,raw,path,x):
    out=raw["out"]
    ensure(tuple(out.shape)==(1,21,*x["x"].shape[-2:]),"unexpected segmentation dimensions")
    return dict(logits=out.numpy(),mask=out.argmax(1)[0].numpy().astype(np.uint8))
