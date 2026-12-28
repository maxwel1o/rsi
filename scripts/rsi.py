"""Routing, stop conditions, and frozen input/output contracts. No model execution here."""
import difflib
from pathlib import Path

from common import ROOT, ensure, read, sample_names, sha, write

FLOW = read(ROOT.parent / "sop/workflow.json")
STEPS = {s["id"]: s for s in FLOW["steps"]}
ORDER = list(STEPS)
ROUTES = {r["key"]: r for r in FLOW["routes"]}
ensure(len(ORDER) == len(FLOW["steps"]) and len(ROUTES) == len(FLOW["routes"]), "duplicate SOP key")
ensure(all(r["skill"] in FLOW["skills"] and str(r["loop"]) in FLOW["loops"]
           for r in FLOW["steps"] + FLOW["routes"]), "unknown workflow reference")


def skill_path(skill):
    return f"skills/{skill}/SKILL.md"


def skill_hashes():
    return {s: sha(ROOT.parent / skill_path(s)) for s in FLOW["skills"]}


# Independent consumer inventories, also checked if a new recipe forgets a field.
FIELDS = {
    "demo": "scores mask", "lraspp": "logits mask", "torchscript": "values",
    "yolop": "det_xywh det_objcls det_raw_s8 det_raw_s16 det_raw_s32 da_seg ll_seg "
             "da_mask ll_mask det_count det_class_ids det_selection_order boxes_rounded overlay drawn_frame",
}


def requirements(args, cfg):
    supplied = getattr(args, "requirements", None)
    ensure(supplied or cfg["recipe"] != "custom",
           "CUSTOM_REQUIREMENTS_REQUIRED: supply independent sample IDs and output rules via --requirements")
    if supplied:
        req = read(supplied)
        ensure(type(req) is dict and set(req) == {"schema","basis","samples","outputs","quality"}
               and type(req["schema"]) is int and req["schema"] == 1, "INVALID_REQUIREMENTS")
        ensure(isinstance(req["basis"], str) and req["basis"].strip(), "REQUIREMENTS_SOURCE_MISSING")
        ensure(type(req["outputs"]) is dict and req["outputs"], "OUTPUT_CONTRACT_REQUIRED")
        ensure(req["samples"] == sample_names(cfg), "REQUIRED_SAMPLE_SCOPE_DIFFERS")
        ensure(req["quality"] in ("required","measure","unmeasured"), "INVALID_QUALITY_MODE")
        ensure(req["quality"] != "required" or cfg["min_iou"] is not None, "QUALITY_THRESHOLD_REQUIRED")
        ensure(req["quality"] != "measure" or cfg["min_iou"] is None, "QUALITY_MODE_CONFLICT")
        ensure(req["quality"] == "unmeasured" or cfg["labels"], "GROUND_TRUTH_REQUIRED")
        ensure(req["quality"] != "unmeasured" or not cfg["labels"], "QUALITY_MODE_CONFLICT")
        return dict(**req, source="external")
    return dict(schema=1, source="recipe", samples=sample_names(cfg),
                outputs=FIELDS[cfg["recipe"]].split(), basis="内置消费字段和本次传入样本。未提供外部全量清单。",
                quality="required" if cfg["min_iou"] is not None else
                        ("measure" if cfg["labels"] else "unmeasured"))


def check_scope(req, cfg, plan):
    ensure(sample_names(cfg) == req["samples"], "REQUIRED_SAMPLE_SCOPE_DIFFERS")
    fields = plan["outputs"]
    ensure(set(req["outputs"]) == set(fields), "REQUIRED_OUTPUT_SCOPE_DIFFERS")
    if req["source"] == "external":
        from common import policy
        policy(dict(plan,outputs=req["outputs"]))
        ensure(req["outputs"] == fields, "REQUIRED_OUTPUT_RULES_DIFFER")
    if cfg["recipe"] in FIELDS:
        ensure(set(fields) == set(FIELDS[cfg["recipe"]].split()), "RECIPE_CONSUMERS_MISSING")


def classify(step, error, result=None):
    """First actionable fault. Matching is conservative for reference/contract failures."""
    text = error.lower()
    if any(k in text for k in ("memoryerror","not enough memory","cannot allocate memory",
                               "out of memory","unable to allocate","paging file is too small","winerror 1455")):
        return "environment"
    if step in ("01","02","R") or any(k in text for k in (
            "evidence_changed","source_weights_","asset_changed","engine_changed",
            "contract_changed","reference_adapter_changed","changed_sample_set","ledger_changed")):
        return "contract"
    if "input_diff" in text or "data_scope_changed" in text:
        return "input"
    if step == "03" or any(k in text for k in (
            "npu_unavailable","environment_drift","insufficient_device_memory",
            "no space left","no module named","torch_npu extension","device_probe_failed")):
        return "environment"
    if step == "05.ref":
        return "contract"
    if step == "04":
        return "input"
    if step == "08" or "unstable " in text or "nonrepeatable" in text:
        return "regression"
    if any(k in text for k in ("export_fields_changed","layout_rank","dtype_mismatch",
                               "empty_or_invalid","archive_set_changed","out_of_order")):
        return "coverage"
    if any(k in text for k in ("unsupported operator","notimplementederror","operator not supported",
                               "could not run '","unsupported op","kernel not found","no kernel")):
        return "operator"
    if result:
        bad = {k for k,v in result["axes"].items() if v["status"]=="failed"}
        if bad & {"numeric","functional"}:
            return "precision"
        if "quality" in bad:
            return "quality"
        if "performance" in bad:
            return "measurement"
    if "nonfinite" in text or "selftest_failed" in text:
        return "precision"
    return "regression" if step in ("06","07") else "model"


def next_action(state):
    row = state["generations"][-1]
    left = state["limit"] - len(state["generations"])
    issue = row.get("issue")
    route = ROUTES.get(issue, {})
    if state["pending"]:
        action = "RECONCILE"
    elif row["status"] == "RUNNING":
        action = "RESUME"
    elif state["active"] and state.get("replay",{}).get("g")==state["active"]:
        action = "COMPLETE" if state["replay"]["passed"] else "REPLAY_FAILED"
    elif row["decision"] == "keep":
        action = "VERIFY_AND_EXPORT"
    elif state["active"]:
        action = "KEEP_ACCEPTED"
    elif issue in ("measurement","contract"):
        action = "STOP_" + issue.upper()
    elif left <= 0:
        action = "BUDGET_EXHAUSTED"
    elif issue == "environment" or row.get("interrupted"):
        action = "CHECK_ENVIRONMENT"
    else:
        action = "NEED_CANDIDATE"
    if action in {"COMPLETE","REPLAY_FAILED","KEEP_ACCEPTED"}:
        route={}
    return dict(action=action, remaining=left, issue=issue, loop=route.get("loop"),
                active=state["active"],delivery=state.get("replay",{}).get("delivery") if action=="COMPLETE" else None,
                skill=skill_path(route["skill"]) if route else None, hint=route.get("hint"),
                first_mismatch=row.get("first_mismatch"), failed_at=row.get("failure"),
                tried=[r["candidate"] for r in state["generations"]])


def capture_diff(job, row, base):
    folder = job / f'g{row["g"]:03d}'
    code = folder / "candidate.py"
    def delta(original):
        a, b = (p.read_text("utf-8-sig", errors="replace").splitlines() for p in (original,code))
        return "\n".join(difflib.unified_diff(a,b,fromfile=original.relative_to(job).as_posix(),
                         tofile=code.relative_to(job).as_posix(),lineterm="")) + "\n"
    for key, past in (("changes", base), ("from_reference",job/"reference.py")):
        f = folder / (key + ".diff")
        diff = delta(past)
        write(f, diff)
        lines = diff.splitlines()[2:]
        row[key]=dict(sha256=sha(f), added=sum(s.startswith("+") for s in lines),
                      removed=sum(s.startswith("-") for s in lines))


def audit_history(job, state):
    from common import inventory, under
    for r in state["generations"]:
        folder = job / f'g{r["g"]:03d}'
        ensure(sha(folder/"candidate.py")==r["candidate"], "CANDIDATE_CHANGED")
        for key in ("changes","from_reference"):
            ensure(sha(folder/(key+".diff"))==r[key]["sha256"], "DIFF_CHANGED")
    for e in state["events"]:
        path=under(job,e["path"])/"receipt.json"
        ensure(sha(path)==e["sha"], "HISTORY_RECEIPT_CHANGED")
        if e["ok"]:
            continue
        files=inventory(path.parent)
        files.pop("receipt.json",None)
        ensure(files==read(path)["files"], "FAILURE_EVIDENCE_CHANGED")


def plan_rows(path):
    doc=read(path)
    ensure(type(doc) is dict and set(doc)=={"schema","candidates"} and
           type(doc["schema"]) is int and doc["schema"]==1, "invalid repair plan")
    rows=doc["candidates"]
    ensure(isinstance(rows,list) and 0<len(rows)<=256,"need 1..256 candidate entries")
    for item in rows:
        ensure(isinstance(item,dict) and set(item)=={"when","candidate","hypothesis","change"} and
               all(type(x) is str and x.strip() for x in item.values()),"invalid repair entry")
        ensure(item["when"] in set(ROUTES)-{"measurement","contract","environment"}, "invalid candidate route")
        code=(path.resolve().parent/item["candidate"]).resolve()
        ensure(code.is_file() and code.suffix==".py","expected a trusted .py candidate")
        item.update(path=code, sha256=sha(code))
    return rows


def loop(job, state, path):
    """Consume only trusted, issue-specific implementations. Reclassify after every attempt."""
    from argparse import Namespace
    from pipeline import retry, basecheck
    basecheck(job,state)
    audit_history(job,state)
    rows=plan_rows(path)
    used=[]
    while True:
        packet=next_action(state)
        if packet["action"]!="NEED_CANDIDATE":
            return used,packet["action"]
        selection=next((x for x in rows if x["when"]==packet["issue"] and
                        x["sha256"] not in packet["tried"]),None)
        if not selection:
            return used,"NEED_CANDIDATE"
        args=Namespace(command="loop",candidate=selection["path"],change=selection["change"],
                       hypothesis=selection["hypothesis"],expected_sha=selection["sha256"])
        retry(job,state,args)
        used.append(len(state["generations"]))
