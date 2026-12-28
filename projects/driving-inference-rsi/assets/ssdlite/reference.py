"""Offline TorchVision 0.23 CPU reference, using the COCO_V1 constructor and transform."""
import hashlib
from pathlib import Path
from unittest.mock import patch

import numpy as np

from common import continuous, discrete, ensure

CHECKSUM = 'a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2'


def describe():
    return {
        'schema': 1, 'name': 'SSDLite320 MobileNetV3 Large COCO_V1', 'engine': 'torch',
        'layout_in': 'C,H,W',
        'outputs': {
            'boxes': continuous('D,XYXY', 0.0, 0.0),
            'scores': continuous('D', 0.0, 0.0),
            'labels': discrete('D', 'int64'),
            'count': discrete('1', 'int64'),
        },
        'basis': (
            'TorchVision 0.23 COCO_V1 SSD.forward in eval mode. Compare every native detection in '
            'NMS order, XYXY in source pixels, confidence, COCO category ID and count. '
            'Same CPU, FP32 kernels, checkpoint, preprocessing and thread count require exact values. '
            'score > 0.001, NMS IoU 0.55, top 300 per class and at most 300 results per image. '
            'When count = 0 use one all-zero placeholder row in each field, ignored by consumers.'
        ),
    }


def preprocess(cfg, path):
    from PIL import Image
    from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights as Weights
    with Image.open(path) as image:
        return {'x': Weights.COCO_V1.transforms()(image.convert('RGB')).numpy()}


def load(cfg):
    import torch
    from torchvision.models.detection import (SSDLite320_MobileNet_V3_Large_Weights as Weights,
                                               ssdlite320_mobilenet_v3_large)
    checkpoint = Path(cfg['weights'])
    ensure(hashlib.sha256(checkpoint.read_bytes()).hexdigest() == CHECKSUM, 'Unexpected checkpoint')
    # Replace only the weight retrieval function, leaving all official model options intact.
    def local_weights(url, *args, **kwargs):
        ensure(url == Weights.COCO_V1.url, 'Unexpected checkpoint request')
        return torch.load(checkpoint, map_location='cpu', weights_only=True)

    with patch('torchvision.models._api.load_state_dict_from_url', local_weights):
        detector = ssdlite320_mobilenet_v3_large(weights=Weights.COCO_V1)

    class OneImage(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.detector = detector

        def forward(self, x):
            return self.detector([x])

    return OneImage()


def postprocess(cfg, raw, path, x):
    ensure(len(raw) == 1 and set(raw[0]) == {'boxes', 'scores', 'labels'}, 'Unexpected SSD output')
    result = {name: value.numpy() for name, value in raw[0].items()}
    count = len(result['scores'])
    ensure(result['boxes'].shape == (count, 4) and result['labels'].shape == (count,),
           'Reference field length mismatch')
    if count == 0:
        result = {key: np.zeros((1,) + value.shape[1:], dtype=value.dtype)
                  for key, value in result.items()}
    result['count'] = np.array([count], dtype=np.int64)
    return result
