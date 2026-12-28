"""Independent, read-only comparison over the original CPU and candidate archives."""
import math
from pathlib import Path
import numpy as np
from common import (archive,ensure,number,policy,read,sample_names,scope,sha,validate_output,
                    validate_item)
from q41.compare_arrays import compare_array,policy as array_policy


def validate_run(path, mode, cfg, rules, code_sha):
    path=Path(path)
    rec=read(path/"run.json")
    names=sample_names(cfg)
    ensure(rec["mode"]==mode and rec["complete"] is True and rec["synchronized"] is True,
           "RUN_NOT_COMPLETE")
    ensure(rec["adapter_sha256"]==code_sha, "CANDIDATE_CHANGED")
    device="cpu" if mode=="reference" else cfg["target"]
    info=rec["info"]
    ensure(info["device"]==device and info["precision"]=="float32", "WRONG_DEVICE_OR_PRECISION")
    ensure(info["parameters"]["devices"]==[device] and info["parameters"]["count"]>0,"MISSING_WEIGHTS")
    if device.startswith("npu:"):
        ensure(info.get("chip") and info.get("torch_npu") and info.get("hf32_conv") is False
               and info.get("hf32_matmul") is False and info.get("precision_mode")=="must_keep_origin_dtype",
               "NPU_OBSERVATION_INCOMPLETE")
    ensure([r["id"] for r in rec["rows"]]==names,"OUT_OF_ORDER")
    repeat=cfg["repeat"] if mode in ("formal","predict") else 1
    warmup=cfg["warmup"] if mode in ("formal","predict") else 0
    ensure(rec["repeat"]==repeat and rec["warmup_per_sample"]==warmup, "MEASUREMENT_BOUNDARY_CHANGED")
    ensure(number(rec["load_ms"]) and rec["load_ms"]>0,"INVALID_LOAD_TIME")
    ensure({f.name for f in path.glob("*.npz")}=={f"{i:04d}.npz" for i in range(len(names))},
           "ARCHIVE_SET_CHANGED")
    for i,row in enumerate(rec["rows"]):
        for key in ("input","output"):
            ensure(row[key]["devices"]==[device] and row[key]["count"]>=1,"DEVICE_OBSERVATION_MISSING")
        for series in ("forward_ms","pipeline_ms"):
            vals=row[series]
            ensure(len(vals)==repeat and all(number(v) and v>0 for v in vals),"INVALID_TIMING")
        ensure(all(a<=b for a,b in zip(row["forward_ms"],row["pipeline_ms"])),"TIMING_ORDER")
        f=path/f"{i:04d}.npz"
        ensure(sha(f)==row["sha256"],"ARRAY_DIGEST_CHANGED")
        validate_output(archive(f),rules)
    return rec


def quality(cfg,root,names):
    if not cfg.get("labels"):
        return dict(status="unmeasured",basis="No task labels supplied. Numerical agreement is not dataset quality.")
    label_key=cfg["quality_key"]
    conf={}
    for i,name in enumerate(names):
        mask=archive(root/f"{i:04d}.npz")[label_key]
        truth=np.load(cfg["labels"][i],allow_pickle=False)
        ensure(truth.shape==mask.shape and mask.ndim==2 and truth.dtype.kind in "iu"
               and mask.dtype.kind in "iu","QUALITY_MASK_SHAPE_OR_TYPE")
        valid=(truth!=cfg["ignore_label"]) if cfg["ignore_label"] is not None else np.ones_like(mask,bool)
        ensure(valid.any(),"empty ground truth")
        ensure(bool((truth[valid]>=0).all() and (mask>=0).all()),"quality IDs must be nonnegative")
        ids=np.union1d(truth[valid],mask[valid])
        ensure(len(ids)<=1024,"too many semantic classes")
        for k in ids:
            a,b=mask==k,truth==k
            counts=conf.setdefault(str(int(k)),[0,0])
            counts[0]+=int(((a&b)&valid).sum())
            counts[1]+=int(((a|b)&valid).sum())
    by_id={key:count[0]/count[1] for key,count in conf.items() if count[1]}
    ensure(by_id,"no valid pixels")
    mean=float(np.mean(list(by_id.values())))
    limit=cfg.get("min_iou")
    return dict(status="measured" if limit is None else ("passed" if mean>=limit else "failed"),
                miou=mean,per_class=by_id,min_iou=limit,evaluated_samples=len(names),
                note="Mean over classes with nonempty union, at output resolution.")


def score(cfg, plan, refroot, root, refsha, candsha, mode="formal"):
    q=policy(plan)
    rules=q["outputs"]
    names=sample_names(cfg)
    scope(q,names)
    a=validate_run(refroot,"reference",cfg,rules,refsha)
    b=validate_run(root,mode,cfg,rules,candsha)
    ensure(a["info"]["engine"]==b["info"]["engine"]==plan["engine"],"ENGINE_CHANGED")
    records=[]
    for i,name in enumerate(names):
        orig=archive(refroot/f"{i:04d}.npz")
        produced=archive(root/f"{i:04d}.npz")
        for key,r in rules.items():
            p={k:r[k] for k in ("kind","rtol","atol") if k in r}
            res=compare_array(key,produced[key],orig[key],r["layout"],r["layout"],array_policy(p,key))
            cont=r["kind"]=="continuous"
            count=res.get("mismatch_count")
            ok=type(count) is int and 0<=count<=r["max_errors"] and not res.get("reason")
            records.append(dict(sample=name,key=key,axis="numeric" if cont else "functional",
                                passed=ok,errors=count,limit=r["max_errors"],
                                elements=int(orig[key].size),max_abs=res.get("max_abs_error"),
                                reason=res.get("reason"),examples=res.get("first_mismatches",[])[:2]))
    axes={}
    for axis in ("numeric","functional"):
        rows=[r for r in records if r["axis"]==axis]
        bad=[r for r in rows if not r["passed"]]
        axes[axis]=dict(status=("failed" if bad else "passed") if rows else "unmeasured",
                        passed=len(rows)-len(bad),checks=len(rows),
                        affected_elements=sum(r["errors"] or 0 for r in rows),
                        compared_elements=sum(r["elements"] for r in rows))
    axes["quality"]=quality(cfg,root,names) if mode in ("formal","predict") else {"status":"unmeasured"}
    measurements={}
    for k in ("forward_ms","pipeline_ms"):
        v=[t for r in b["rows"] for t in r[k]]
        measurements[k]=dict(median=float(np.median(v)),p95=float(np.percentile(v,95)),n=len(v))
    cap=cfg.get("max_forward_p95_ms") if mode=="formal" else None
    status="measured" if cap is None else ("passed" if measurements["forward_ms"]["p95"]<=cap else "failed")
    axes["performance"]=dict(status=status,load_ms=b["load_ms"],max_forward_p95_ms=cap,**measurements)
    passed=not any(x["status"]=="failed" for x in axes.values())
    return dict(passed=passed,mode=mode,axes=axes,records=records,device=b["info"],
                reference_count=len(a["rows"]),samples=len(names),
                first_failure=next((v for v in records if not v["passed"]),None))


def regression(cfg, plan, refroot, formal, rerun, refsha, candsha):
    """Fresh prediction from raw inputs, checked independently against both anchors."""
    check = score(cfg,plan,refroot,rerun,refsha,candsha,"predict")
    expected = validate_run(formal,"formal",cfg,plan["outputs"],candsha)
    records = []
    for i, name in enumerate(sample_names(cfg)):
        original = archive(formal/f"{i:04d}.npz")
        observed = archive(rerun/f"{i:04d}.npz")
        for key, rule in plan["outputs"].items():
            p = array_policy({k: rule[k] for k in ("kind","atol","rtol") if k in rule},key)
            diff = compare_array(key,observed[key],original[key],rule["layout"],rule["layout"],p)
            count = diff.get("mismatch_count")
            records.append(dict(sample=name,key=key,errors=count,max_abs=diff.get("max_abs_error"),
                passed=type(count) is int and 0<=count<=rule["max_errors"] and not diff.get("reason"),
                exact=observed[key].shape==original[key].shape and observed[key].tobytes()==original[key].tobytes()))
    same = expected["info"] == check["device"]
    passed = same and check["passed"] and all(r["passed"] for r in records)
    return dict(passed=passed, same_environment=same, vs_reference=check, records=records,
                compared=len(records), identical=sum(r["exact"] for r in records),
                first_failure=check["first_failure"] or next((r for r in records if not r["passed"]),None))
