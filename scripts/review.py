"""Offline source review, structured incident triage and evidence-backed reuse."""
from pathlib import Path
import re
import os
from common import (read,write,ensure,engine,digest,inventory,sha,now,under,
                    source_inventory,policy,ROOT)
from pipeline import basecheck,gen_of,candidate_path,location,verify,linked,frozen,make_request

RULES={
 "device":(r"\.cuda\s*\(|cuda:(?:\d+)|torch\.cuda\.|device\s*=\s*['\"]cuda",
           "检查工厂张量、设备常量与同步方式，优先从输入派生设备，逐个验证设备和数据类型。"),
 "custom_op":(r"CUDAExtension|torch\.ops\.|load_ext\(|mmcv\.ops|deform_attn|torch\.utils\.cpp_extension",
              "收集算子签名、参考算例与边界。先验证等价张量实现，不能直接删除自定义算子。"),
 "sparse":(r"spconv|SparseConv|voxelize|Voxelization|scatter_nd|dynamic_scatter",
           "核对坐标次序、越界规则、重复点归并、空体素、截断与容量上限。"),
 "geometry":(r"lidar2img|ego2global|cam2ego|intrinsic|grid_sample\(|align_corners",
             "核对坐标系、矩阵左右乘、单位、相机次序、裁剪和插值的像素定义。"),
 "state":(r"prev_bev|prev_frame|can_bus|scene_token|prev_exists|temporal_attn",
          "确认按序列分组与场景切换清空缓存。当前自动计时仅适合无状态输入，显式打包完整时序窗口。"),
 "postprocess":(r"\bnms\(|non_max_suppression|topk\(|argmax\(|decode_bbox",
                "冻结候选排序、阈值、空结果、掩码、坐标回投和最终业务字段。"),
 "precision":(r"\.half\(\)|bfloat16|autocast\(|force_fp32|allow_tf32|allow_hf32",
              "冻结原始精度。先核对 FP32 的输入、层间和输出，未经确认不启用混合精度。")
}


def inspect(repo):
    repo=Path(repo).resolve()
    inv=source_inventory(repo)
    ensure(inv,"no recognized sources")
    found={}
    entries=[]
    for path in inv:
        if not path.lower().endswith((".py",".cpp",".cu",".h")):
            continue
        if re.search(r"(demo|infer|predict|evaluate|export|test)\w*\.py$",path,re.I):
            entries.append(path)
        with (repo/path).open(encoding="utf8",errors="replace") as src:
            for n,line in enumerate(src,1):
                if line.strip().startswith(("#","//")):
                    continue
                for tag,(pattern,action) in RULES.items():
                    if re.search(pattern,line):
                        row=found.setdefault(tag,{"count":0,"locations":[],"check":action})
                        row["count"]+=1
                        if len(row["locations"])<10:
                            row["locations"].append(dict(file=path,line=n))
    return dict(status="STATIC_HINTS_ONLY",root=str(repo),source_digest=digest(inv),
                source_files=len(inv),possible_entries=entries[:30],checks=found,
                requires_review=["真实推理入口和权重结构","预处理与后处理消费者","参考可用性与判据依据",
                                 "自定义核运行条件","时序状态与批次顺序"])


def first_problem(job,row):
    path=job/f'g{row["g"]:03d}'/row.get("failure","07")
    if (path/"receipt.json").exists():
        rec=read(path/"receipt.json")
        files=inventory(path)
        files.pop("receipt.json",None)
        ensure(rec["files"]==files,"failure evidence changed")
    for file in ("selftest.json","acceptance.json","regression.json"):
        if (path/file).is_file():
            return read(path/file).get("first_failure")
    return None


def triage(job,state,row):
    step=row.get("failure")
    error=row.get("error","")
    message={
        "01":"检查原始文件和版本，源资产变更应建立新任务。",
        "02":"从原始入口恢复可信参考适配器，确认每个外部消费者并创建新任务。",
        "R":"确认样本与容差来源、功能字段、计数上限及标签定义。更改判据应新立任务。",
        "03":"检查目标设备可见性、驱动、依赖和可用容量。保留约定目标，环境恢复后返修。",
        "04":"定位样本与输入字段，逐项核对解码、布局、范围和坐标变换。",
        "05.ref":"先恢复独立参考，逐项比对原始预处理和保存输入的 dtype、形状、通道和内容。",
        "05":"对照输入和首个不一致输出，逐层定位首个越界的张量，单独验证算子。",
        "06":"查同一候选和环境下的重复性、资源状态与计时边界，核实原执行已结束。",
        "07":"分开审查数值、功能、任务指标和时延，修复实现后重新自测，保持判据不变。"}
    hint=message.get(step,"没有失败记录。可以核验当前已采用的候选。")
    for token,advice in [
          ("INPUT_DIFF","修正候选的读取、归一化、通道、缩放和布局。不要修改独立参考。"),
          ("EXPORT_FIELDS_CHANGED","补齐冻结的原始输出和下游功能数组，先核对键名、维度和类型。"),
          ("DEVICE_MISMATCH","从输入设备派生常量，注册未绑定的网格和缓存，并检查返回张量的位置。"),
          ("No module named","将缺失依赖装到当前执行解释器，重新从资源准备检查。"),
          ("unstable decision","检查排序相等项、随机数、状态重置和异步同步，重复确认最终决策。"),
          ("out of memory","在相同口径下释放本任务无用缓存，核对批次和内存。更改输入范围须新立任务。")]:
        if token in error:
            hint=advice
            break
    from rsi import ROUTES, skill_path
    route=ROUTES.get(row.get("issue"),{})
    if row.get("issue")=="environment":
        hint="核对依赖、设备和主机可用内存。分配失败先检查并发任务占用，资源恢复后重新探测。"
    return dict(issue=row.get("issue"),skill=skill_path(route["skill"]) if route else None,
                loop=route.get("loop"),strategy=route.get("hint"),
                g=row["g"],status=row["status"],failure=step,restart=row.get("restart"),hint=hint,
                first_mismatch=first_problem(job,row) if step else None,
                error=error or None,active=state["active"],pending=state["pending"])


def trace(job,state,out,index,pattern,atol,rtol,limit,g=None):
    """Probe aligned module boundaries. Diagnostic records cannot become formal outputs."""
    ctx=basecheck(job,state)
    row=gen_of(state,g)
    linked(job,state,row)
    cfg=ctx["cfg"].copy()
    ensure(not state["pending"] and "04" in row["links"],"trace requires bound input and no outstanding worker")
    ensure(0<=index<len(cfg["samples"]) and 1<=limit<=4096,"invalid sample or size limit")
    args=dict(sample=index,pattern=pattern,atol=atol,rtol=rtol,limit_mb=limit)
    plan=frozen(job,row)
    ensure(plan["engine"]=="torch","layer trace requires torch")
    ensure(0<=atol<float("inf") and 0<=rtol<float("inf"),"bad diagnostic tolerance")
    re.compile(pattern)
    out=out.resolve()
    ensure(not out.is_relative_to(job) and not out.is_relative_to(ROOT.parent),
           "put diagnosis outside job and skill")
    out.mkdir(parents=True,exist_ok=False)
    for side in ("reference","candidate"):
        folder=out/side
        folder.mkdir()
        ref=side=="reference"
        make_request(folder,"trace",cfg,plan,side=side,options=args,inputs=str(location(job,row,"04")),
                     adapter=str(job/"reference.py" if ref else candidate_path(job,row)),
                     code_sha256=ctx["reference_sha256"] if ref else row["candidate"])
    import numpy as np
    refs=read(out/"reference"/"index.json")
    candidates=read(out/"candidate"/"index.json")
    def mapping(data):
        return {(a["layer"],a["call"],a["tensor"]):a for a in data["rows"]}
    other=mapping(candidates)
    result=[]
    for key,a in mapping(refs).items():
        b=other.pop(key,None)
        r={"layer":a["layer"],"call":a["call"],"tensor":a["tensor"],"shape":a["shape"]}
        if b is None:
            r["status"]="unpaired"
        elif a["shape"]!=b["shape"] or a["dtype"]!=b["dtype"]:
            r["status"]="metadata_diff"
        elif "file" not in a or "file" not in b:
            r["status"]="not_saved"
        else:
            x=np.load(under(out/"reference",a["file"]),allow_pickle=False)
            y=np.load(under(out/"candidate",b["file"]),allow_pickle=False)
            same=np.isclose(y,x,atol=atol,rtol=rtol) if x.dtype.kind=="f" else y==x
            r.update(status="equal" if same.all() else "outside",errors=int((~same).sum()),
                     max_abs=float(np.max(np.abs(y.astype("float64")-x.astype("float64")))) if x.size else 0.)
        result.append(r)
    ensure(result,"no matched reference modules, check --pattern")
    first=next((v for v in result if v["status"] in ("metadata_diff","outside")),None)
    data=dict(status="DIAGNOSTIC_ONLY",sample=Path(cfg["samples"][index]).name,g=row["g"],options=args,
              first_observed_difference=first,compared=sum(v["status"] in ("equal","outside") for v in result),
              unavailable=sum(v["status"] in ("unpaired","not_saved") for v in result),
              extra_candidate_tensors=len(other),layers=result,certifies_acceptance=False)
    write(out/"comparison.json",data)
    return {k:v for k,v in data.items() if k!="layers"}


def learn(job,state):
    accepted=state["active"]
    ensure(accepted,"only a verified result can supply a reusable observation")
    result=verify(job,state)
    ctx=basecheck(job,state)
    row=gen_of(state,accepted)
    earlier=gen_of(state,row["source_generation"]) if row["source_generation"] else None
    observation=dict(schema=1,role="advisory_only",model=ctx["cfg"]["recipe"],engine=engine(),
      device=ctx["cfg"]["target"],source=digest(ctx["assets"]["source"]),precision="float32",
      plan=digest(frozen(job,row)),samples=result["samples"],candidate=row["candidate"],
      receipt=row["links"]["07"]["sha"],recorded=now(),decision=row["decision"],action=row["change"],
      antecedent=None,axes=result["axes"],limits="Review applicability and rerun a new baseline and acceptance. Never import thresholds or receipts.")
    observation["history"]=[dict(g=r["g"],issue=r.get("issue"),hypothesis=r.get("hypothesis"),
        change=r["change"],decision=r["decision"],step=r.get("failure")) for r in state["generations"][:accepted]]
    if earlier:
        linked(job,state,earlier)
        observation["antecedent"]=dict(step=earlier.get("failure"),decision=earlier["decision"],
                                       candidate=earlier["candidate"],metrics=earlier.get("metrics"))
    return dict(observation=observation,sha256=digest(observation))


def suggest(job,state,directory):
    ctx=basecheck(job,state)
    row=gen_of(state)
    plan=digest(frozen(job,row))
    found=[]
    for f in sorted(directory.glob("*.json")):
        d=read(f)
        if "observation" not in d:continue
        o=d["observation"]
        ensure(digest(o)==d["sha256"] and o["role"]=="advisory_only","invalid observation")
        if o["model"]==ctx["cfg"]["recipe"] and o["plan"]==plan and o["device"].split(":")[0]==ctx["cfg"]["target"].split(":")[0]:
            found.append(dict(path=f.name,source_match=digest(ctx["assets"]["source"])==o["source"],
                              history=o.get("history",[]),action=o["action"],receipt=o["receipt"],antecedent=o["antecedent"]))
    return dict(status="SUGGESTIONS_ONLY",applied=False,items=found)
