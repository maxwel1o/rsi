"""Offline CPU inference with the TorchVision SSDLite320 COCO_V1 architecture."""
import hashlib
from pathlib import Path

import numpy as np
from common import ensure


def preprocess(cfg, path):
    from PIL import Image
    with Image.open(path) as source:
        rgb = np.asarray(source.convert('RGB'), dtype=np.float32)
    return {'x': np.ascontiguousarray(rgb.transpose(2, 0, 1) / np.float32(255.0))}


def load(cfg):
    import torch
    from torchvision.models.detection import (SSDLite320_MobileNet_V3_Large_Weights as Weights,
                                               ssdlite320_mobilenet_v3_large)

    checkpoint = Path(cfg['weights'])
    ensure(hashlib.sha256(checkpoint.read_bytes()).hexdigest() ==
           'a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2',
           'Expected local SSDLite320 MobileNetV3 Large COCO_V1 checkpoint')
    categories = Weights.COCO_V1.meta['categories']

    class Detector(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.ssd = ssdlite320_mobilenet_v3_large(
                weights=None, weights_backbone=None, num_classes=len(categories))
            state = torch.load(checkpoint, weights_only=True, map_location='cpu')
            self.ssd.load_state_dict(state, strict=True)

        def forward(self, x):
            # Let SSD handle its own 320x320 resize, normalization, NMS and inverse transform.
            return self.ssd([x])[0]

    return Detector()


def postprocess(cfg, raw, path, x):
    ensure(set(raw) == {'boxes', 'labels', 'scores'}, 'Unexpected SSD output keys')
    boxes, labels, scores = (raw[k].numpy() for k in ('boxes', 'labels', 'scores'))
    n = len(scores)
    ensure(n <= 300 and boxes.shape == (n, 4) and labels.shape == scores.shape == (n,),
           'Output shape mismatch')
    if n:
        h, w = x['x'].shape[-2:]
        ensure(np.all((labels > 0) & (labels <= 90)), 'Invalid COCO ID')
        ensure(np.all((scores > 0.001) & (scores <= 1)) and np.all(scores[1:] <= scores[:-1]),
               'Invalid SSD score or order')
        ensure(np.all(boxes[:, :2] <= boxes[:, 2:]) and np.all(boxes >= 0)
               and np.all(boxes[:, 2:] <= np.array([w, h]) + 1e-3), 'Invalid XYXY coordinates')
    else:
        boxes = np.zeros((1, 4), dtype=np.float32)
        scores = np.zeros(1, dtype=np.float32)
        labels = np.zeros(1, dtype=np.int64)
    return {'boxes': boxes, 'scores': scores, 'labels': labels, 'count': np.array([n], np.int64)}
