"""FP32 adaptation for hustvl/YOLOP (tested upstream revision 8d8f68d).
No upstream model implementation is copied. Run only on a trusted checkout.
"""
from functools import lru_cache
import numpy as np
from common import ensure,continuous,discrete


def describe():
    rules={
        "det_xywh":continuous("N,B,F",0.1,1e-4),
        "det_objcls":continuous("N,B,F",1e-5,1e-4),
        **{f"det_raw_s{s}":continuous("N,A,Y,X,F",1e-4,1e-4) for s in (8,16,32)},
        "da_seg":continuous("N,C,H,W",1e-5,1e-4),
        "ll_seg":continuous("N,C,H,W",1e-5,1e-4),
        "da_mask":discrete("H,W","int32"),"ll_mask":discrete("H,W","int32"),
        "det_count":discrete("one"),"det_class_ids":discrete("K"),
        "det_selection_order":discrete("K"),"boxes_rounded":discrete("K,xyxy"),
        "overlay":discrete("H,W,C","uint8"),"drawn_frame":discrete("H,W,C","uint8")}
    return dict(schema=1,name="YOLOP · end-to-end",engine="torch",layout_in="N,C,H,W",
                outputs=rules,basis="YOLOP demo consumers at 640 auto-letterbox/BGR. "
                "Per-field FP32 tolerances follow the six-frame comparison design. "
                "Use fixed palette, exact masks and original CPU NMS. Not the R76 service task.")


@lru_cache(maxsize=1)
def decode(path):
    from lib.dataset import LoadImages
    actual,image,original,_,shapes=next(iter(LoadImages(str(path),img_size=640)))
    ensure(path.samefile(actual),"LOAD_ID_MISMATCH")
    return image,original,shapes


def preprocess(cfg,path):
    from torchvision import transforms as T
    image=decode(path)[0]
    # The upstream image loader returns BGR. Do not silently convert to RGB.
    norm=T.Normalize([.485,.456,.406],[.229,.224,.225])
    return {"x":norm(T.ToTensor()(image)).unsqueeze(0).numpy()}


def load(cfg):
    import torch
    from lib.config import cfg as source_cfg
    from lib.models import get_net
    model=get_net(source_cfg)
    state=torch.load(cfg["weights"],map_location="cpu",weights_only=True)["state_dict"]
    model.load_state_dict(state,strict=True)
    ensure(model.names[0]=="0","unknown class mapping")
    return model


def configure(model,cfg,device):
    # In this source version stride and the grid list are not registered buffers.
    det=model.model[model.detector_index]
    det.stride=det.stride.to(device)
    det.grid=[t.to(device) for t in det.grid]
    model.stride=det.stride


def postprocess(cfg,raw,path,x):
    import torch
    import cv2
    from lib.core.general import non_max_suppression, scale_coords, xywh2xyxy
    from lib.utils import show_seg_result, plot_one_box
    cv2.setNumThreads(1)
    (_,source,shapes)=decode(path)
    original=source.copy()
    (pred,heads),da,ll=raw
    ensure(len(heads)==3 and pred.ndim==3 and pred.shape[0]==1 and pred.shape[2]==6,"unexpected detection head")
    h,w=x["x"].shape[-2:]
    px,py=map(int,shapes[1][1])
    ratio=shapes[1][0][1]
    def mask(scores):
        cropped=scores[:,:,py:h-py,px:w-px]
        out=torch.nn.functional.interpolate(cropped,scale_factor=int(1/ratio),mode="bilinear")
        ensure(tuple(out.shape[-2:])==tuple(original.shape[:2]),"outside upstream demo scale contract")
        return out.max(1).indices.int()[0].numpy()
    a,b=mask(da),mask(ll)
    overlay=show_seg_result(original,(a,b),0,0,is_demo=True)
    drawn=overlay.copy()
    detections=non_max_suppression(pred.clone(),conf_thres=.25,iou_thres=.45,classes=None,agnostic=False)[0]
    count=len(detections)
    # A single padded slot represents no detections, guarded by det_count.
    classes=np.full(max(1,count),-1,dtype=np.int64)
    order=classes.copy()
    boxes=np.full((max(1,count),4),-1,dtype=np.int64)
    if count:
        xyxy=xywh2xyxy(pred[0,:,:4])
        scores=pred[0,:,4]*pred[0,:,5]
        for j,d in enumerate(detections):
            hit=((xyxy==d[:4]).all(1)&(scores==d[4])).nonzero().reshape(-1)
            ensure(len(hit)==1,"AMBIGUOUS_DETECTION_ID")
            order[j]=int(hit[0])
        detections[:,:4]=scale_coords((h,w),detections[:,:4],drawn.shape).round()
        boxes[:]=detections[:,:4].long().numpy()
        classes[:]=detections[:,5].long().numpy()
        for *corners,conf,cls in reversed(detections):
            plot_one_box(corners,drawn,label=f"{int(cls)} {conf:.2f}",color=[37,175,245],line_thickness=2)
    return dict(det_xywh=pred[:,:,:4].numpy(),det_objcls=pred[:,:,4:].numpy(),
                **{f"det_raw_s{s}":v.numpy() for s,v in zip((8,16,32),heads)},
                da_seg=da.numpy(),ll_seg=ll.numpy(),da_mask=a,ll_mask=b,
                det_count=np.array([count],dtype="int64"),det_class_ids=classes,det_selection_order=order,
                boxes_rounded=boxes,overlay=overlay,drawn_frame=drawn)
