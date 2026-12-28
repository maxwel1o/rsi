"""Durable standalone runner. No connection to the expert system or its credentials."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
import uuid

from common import (ROOT, Problem, Q41, VERSION, digest, engine,
                    ensure, freeze_inputs, inventory, module,
                    now, number, policy, q41, read, sample_names, scope, sha, under, write)

from rsi import (ORDER, STEPS, capture_diff, classify, audit_history, next_action, requirements,
                 skill_hashes, check_scope)


def resolve_samples(path, recipe):
    p=Path(path).resolve()
    ensure(p.exists(),"sample directory or file missing")
    suffixes={"lraspp":{".jpg",".jpeg",".bmp",".png",".webp"},
              "yolop":{".jpg",".jpeg",".bmp",".png"},
              "demo":{".npy"},"torchscript":{".npy"}}.get(recipe)
    rows=[p] if p.is_file() else sorted(q for q in p.iterdir()
                                        if q.is_file() and not q.name.startswith(".")
                                        and (not suffixes or q.suffix.lower() in suffixes))
    ensure(rows and len(rows)<=512, "need 1..512 samples per run")
    ensure(all(not q.is_symlink() and (not suffixes or q.suffix.lower() in suffixes) for q in rows),
           "unsupported sample or link")
    return [str(q) for q in rows]


def source_adapter(args):
    if args.recipe=="custom":
        ensure(args.reference,"custom requires --reference original_adapter.py")
        return Path(args.reference).resolve()
    ensure(not args.reference,"--reference requires --recipe custom")
    return ROOT/"recipes"/(args.recipe+".py")


def bind(args,job):
    ensure(re.fullmatch(r"cpu|npu:(?:0|[1-9][0-9]*)",args.target),"explicit cpu or npu:N target required")
    ensure(0<=args.warmup<=10000 and 1<=args.repeat<=10000 and 1<=args.threads<=256,"invalid timing controls")
    ensure(args.timeout>0,"invalid worker timeout")
    fraction=getattr(args,"npu_memory_fraction",None)
    headroom=getattr(args,"min_free_mib",None)
    ensure(fraction is None or args.target.startswith("npu:") and 0<fraction<=1,"invalid NPU memory fraction")
    ensure(headroom is None or args.target.startswith("npu:") and headroom>0,"invalid NPU minimum free memory")
    if args.max_forward_p95_ms is not None:
        ensure(number(args.max_forward_p95_ms) and args.max_forward_p95_ms>0,"latency limit must be >0")
    ensure(args.ignore_label is None or args.labels, "--ignore-label requires labels")
    ensure(args.min_iou is None or (0<=args.min_iou<=1 and args.labels),"invalid quality gate")
    ensure(1<=args.max_generations<=1000, "max-generations must be 1..1000")
    repo=str(Path(args.repo).resolve()) if args.repo else None
    if repo:
        ensure(not job.is_relative_to(Path(repo)),"put --job outside source tree")
    ensure(args.recipe!="yolop" or repo,"YOLOP requires --repo")
    samples=resolve_samples(args.samples,args.recipe)
    labels=[]
    if args.labels:
        labels=[str(Path(args.labels).resolve()/(Path(s).stem+".npy")) for s in samples]
        ensure(len(set(labels))==len(samples) and set(labels).isdisjoint(samples),"ambiguous or non-independent labels")
    if Path(args.samples).is_dir():
        ensure(not job.is_relative_to(Path(args.samples).resolve()), "put --job outside samples directory")
    cfg=dict(recipe=args.recipe,repo=repo,weights=str(Path(args.weights).resolve()),samples=samples,
             target=args.target,npu_memory_fraction=fraction,min_free_mib=headroom,warmup=args.warmup,repeat=args.repeat,threads=args.threads,timeout=args.timeout,
             quality_key=args.quality_key,min_iou=args.min_iou,labels=labels,ignore_label=args.ignore_label,
             max_forward_p95_ms=args.max_forward_p95_ms,sample_root=str(Path(args.samples).resolve()),
             options=read(args.options) if args.options else {})
    ensure(type(cfg["options"]) is dict,"adapter options must be a JSON object")
    ensure(not args.options or args.recipe=="custom","--options is only valid for custom adapters")
    if args.labels:
        ensure(not job.is_relative_to(Path(args.labels).resolve()), "put job outside labels directory")
        ensure(set(map(lambda p:Path(p).resolve(),samples)).isdisjoint(
               Path(p).resolve() for p in labels),"labels are sample files")
    if args.fallback:
        ensure(Path(args.fallback).is_file(),"fallback adapter missing")
    return cfg


def make_request(root,op,cfg,plan,**kw):
    """Store only public execution parameters. References and thresholds are not given to formal forwards as truth."""
    request=root/"request.json"
    run_cfg=dict(cfg,role=op)
    if op!="judge":
        for key in ("labels","min_iou","ignore_label","max_forward_p95_ms","sample_root"):
            run_cfg.pop(key,None)
    write(request,dict(op=op,cfg=run_cfg,plan=plan,**kw))
    env={**os.environ,"PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1",
         "OMP_NUM_THREADS":str(cfg["threads"]),"OPENBLAS_NUM_THREADS":"1","MPLBACKEND":"Agg",
         "MPLCONFIGDIR":os.environ.get("MPLCONFIGDIR",str(root/"mpl-cache"))}
    with (root/"log.txt").open("w",encoding="utf8") as f:
        proc=subprocess.Popen([sys.executable,"-B","-X","utf8",str(ROOT/"worker.py"),str(request)],
                              stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,
                              cwd=root,env=env)
        write(root/"worker.json",dict(pid=proc.pid,op=op,started=now()))
        try:
            rc=proc.wait(timeout=cfg["timeout"])
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            write(root/"exit.json",dict(code=proc.returncode,stopped=now(),interrupted=True))
            raise
    write(root/"exit.json",dict(code=rc,stopped=now()))
    if rc:
        lines=(root/"log.txt").read_text("utf8",errors="replace").splitlines()
        detail=next((s for s in reversed(lines) if any(w in s for w in ("Error:","Problem:","Exception:"))),
                    lines[-1] if lines else "see worker log")
        raise Problem(f"{op} exited {rc}: {detail[:520]}")


def create(job,args):
    ensure(not any(p.name!=".lock" for p in job.iterdir()),"JOB_EXISTS: use status / resume / verify or a fresh directory")
    cfg=bind(args,job)
    source=source_adapter(args)
    candidate=Path(args.candidate).resolve() if args.candidate else source
    ensure(source.is_file() and candidate.is_file(),"adapter file absent")
    req=requirements(args,cfg)
    assets=freeze_inputs(cfg)
    with (job/"reference.py").open("xb") as f:
        f.write(source.read_bytes())
    root=dict(v=VERSION,mode="standalone",job_id=uuid.uuid4().hex,at=now(),cfg=cfg,assets=assets,
              reference_sha256=sha(job/"reference.py"),engine_sha256=engine(),roles=skill_hashes(),q41_roles=q41(),bundle=Q41,
              requirements=req,limit=args.max_generations,
              fallback_sha256=sha(args.fallback) if args.fallback else None)
    write(job/"contract.json",root)
    state=dict(root=digest(root),limit=root["limit"],events=[],generations=[],active=None,pending=None,status="NEW")
    begin(job,state,candidate,"baseline",args.initial_change,"01",hypothesis="验证给定候选能否完整保留原模型行为")
    return state


def save(job,state):
    payload={k:v for k,v in state.items() if k!="ledger_sha256"}
    state["ledger_sha256"]=digest(payload)
    write(job/"state.json",state)


def read_state(job):
    state=read(job/"state.json")
    payload={k:v for k,v in state.items() if k!="ledger_sha256"}
    ensure(state.get("ledger_sha256")==digest(payload),"LEDGER_CHANGED")
    rows=state["generations"]
    ensure(rows and [r["g"] for r in rows]==list(range(1,len(rows)+1)),"GENERATION_ORDER_CHANGED")
    active=state["active"]
    kept=[r["g"] for r in rows if r["status"]=="PASSED" and r["decision"]=="keep"]
    ensure(active==(kept[-1] if kept else None),"ACTIVE_GENERATION_CHANGED")
    return state


def gen_of(state,g=None):
    return state["generations"][(g or len(state["generations"]))-1]


def basecheck(job,state,check_assets=True):
    root=read(job/"contract.json")
    ensure(state["root"]==digest(root),"CONTRACT_CHANGED")
    ensure(root["reference_sha256"]==sha(job/"reference.py"),"REFERENCE_ADAPTER_CHANGED")
    ensure(root["engine_sha256"]==engine() and root["roles"]==skill_hashes() and root["q41_roles"]==q41(),"ENGINE_CHANGED: use original release")
    ensure(root["limit"]==state["limit"],"BUDGET_CHANGED")
    if check_assets:
        ensure(resolve_samples(root["cfg"]["sample_root"],root["cfg"]["recipe"])==root["cfg"]["samples"],"CHANGED_SAMPLE_SET")
        ensure(freeze_inputs(root["cfg"])==root["assets"],"SOURCE_WEIGHTS_SAMPLES_OR_LABELS_CHANGED: start a new job")
    return root


def begin(job,state,code,reason,change,point,parent=None,hypothesis=None,expected_sha=None):
    g=len(state["generations"])+1
    ensure(g<=state["limit"], "BUDGET_EXHAUSTED")
    ensure(change.strip(), "describe actual changes")
    raw=Path(code).read_bytes()
    if expected_sha:
        import hashlib
        ensure(hashlib.sha256(raw).hexdigest()==expected_sha,"CANDIDATE_CHANGED")
    folder=job/f"g{g:03d}"
    folder.mkdir()
    path=folder/"candidate.py"
    path.write_bytes(raw)
    original=gen_of(state,parent)["links"] if state["generations"] else {}
    past={k:original[k] for k in ORDER[:ORDER.index(point)] if k in original}
    row=dict(g=g,source_generation=parent if parent else (g-1 or None),parent_best=state["active"],
             reason=reason,change=change,point=point,candidate=sha(path),links=past,
             status="RUNNING",decision="pending",created=now())
    prior=gen_of(state,parent) if parent else None
    row.update(hypothesis=hypothesis or change,responds_to=prior.get("issue") if prior else None)
    capture_diff(job,row,candidate_path(job,prior) if prior else job/"reference.py")
    state["generations"].append(row)
    state.update(status="RUNNING",pending=None)
    save(job,state)
    return row


def candidate_path(job,row):
    return job/f'g{row["g"]:03d}'/"candidate.py"


def location(job,row,step):
    return under(job,row["links"][step]["path"])


def linked(job,state,row):
    ensure(sha(candidate_path(job,row))==row["candidate"],"CANDIDATE_CHANGED")
    previous={}
    for step,link in row["links"].items():
        ensure(step in ORDER,"unexpected step")
    for step in ORDER:
        if step not in row["links"]:
            break
        link=row["links"][step]
        root=location(job,row,step)
        path=root/"receipt.json"
        ensure(path.is_file() and sha(path)==link["sha"], "RECEIPT_CHANGED:"+step)
        data=read(path)
        ensure(data["step"]==step and data["success"] is True and data["contract"]==state["root"]
               and data["deps"]==previous and data["generation"]<=row["g"],"DEPENDENCY_CHANGED:"+step)
        ensure(link["path"]==f'g{data["generation"]:03d}/'+step,"RECEIPT_RELOCATED")
        if step in ("04","05","06","07","08"):
            ensure(data["candidate"]==row["candidate"],"CANDIDATE_BINDING:"+step)
        current=inventory(root)
        current.pop("receipt.json",None)
        ensure(current==data["files"],"EVIDENCE_CHANGED:"+step)
        previous[step]=link["sha"]
    ensure(len(previous)==len(row["links"]),"STEP_GAP")
    return previous


def frozen(job,row):
    data=read(location(job,row,"R")/"freeze.json")
    ensure(data["plan_hash"]==digest(data["plan"]),"FREEZE_CHANGED")
    return policy(data["plan"])


def execute(job,state,ctx,row,step,out):
    cfg=ctx["cfg"]
    ref=job/"reference.py"
    code=candidate_path(job,row)
    need=lambda k: location(job,row,k)
    if step=="01":
        a=ctx["assets"]
        write(out/"baseline.json",dict(repo_files=len(a["source"]),source_sha256=digest(a["source"]),
                                       weights_sha256=a["weights"]["sha256"],samples=sample_names(cfg),
                                       task=ctx["job_id"],target=cfg["target"],mode=ctx["mode"]))
    elif step=="02":
        desc=module(ref).describe()
        write(out/"assessment.json",dict(plan=desc,upstream_adapter=ctx["reference_sha256"],
                                        targets=[cfg["target"]],source=ctx["cfg"]["repo"],
                                        dependency="CPU reference → target forward → independent archive reader"))
    elif step=="R":
        plan=policy(read(need("02")/"assessment.json")["plan"])
        check_scope(ctx["requirements"],cfg,plan)
        ensure(plan["engine"]!="numpy" or cfg["target"]=="cpu","NUMPY_DEMO_IS_CPU_ONLY")
        if cfg["labels"]:
            ensure(plan["outputs"].get(cfg["quality_key"],{}).get("kind")=="discrete","expected discrete label key")
        write(out/"freeze.json",dict(contract_sha256=state["root"],plan=plan,plan_hash=digest(plan),
                                     scope=scope(plan,sample_names(cfg)),requirements=ctx["requirements"],
                                     max_forward_p95_ms=cfg["max_forward_p95_ms"],min_iou=cfg["min_iou"]))
    else:
        plan=frozen(job,row)
        if step=="03":
            make_request(out,"probe",cfg,plan)
            ensure(read(out/"ready.json")["ready"] is True,"not ready")
        elif step=="04":
            make_request(out,"input",cfg,plan,adapter=str(code),code_sha256=row["candidate"])
            ensure([v["id"] for v in read(out/"inputs.json")]==sample_names(cfg),"DATA_SCOPE_CHANGED")
        elif step in ("05.ref","05","06"):
            from judge import validate_run,score
            op={"05.ref":"reference","05":"selftest","06":"formal"}[step]
            adapter=ref if step=="05.ref" else code
            expected=ctx["reference_sha256"] if adapter==ref else row["candidate"]
            make_request(out,op,cfg,plan,adapter=str(adapter),code_sha256=expected,inputs=str(need("04")))
            valid=validate_run(out,op,cfg,plan["outputs"],expected)
            if step!="05.ref":
                ready=read(need("03")/"ready.json")["info"]
                for key,value in ready.items():
                    ensure(valid["info"].get(key)==value,"ENVIRONMENT_DRIFT:"+key)
            if step=="05":
                result=score(cfg,plan,need("05.ref"),out,ctx["reference_sha256"],row["candidate"],"selftest")
                write(out/"selftest.json",result)
                if not result["passed"]:
                    raise Problem("SELFTEST_FAILED:"+str(result["first_failure"])[:285])
                write(out/"candidate.json",dict(code=row["candidate"],input=row["links"]["04"]["sha"],
                                                freeze=row["links"]["R"]["sha"],files=scope(plan,sample_names(cfg))))
        elif step=="07":
            make_request(out,"judge",cfg,plan,run=str(need("06")),ref=str(need("05.ref")),
                         refsha=ctx["reference_sha256"],candsha=row["candidate"])
            result=read(out/"acceptance.json")
            if not result["passed"]:
                raise Problem("ACCEPTANCE_FAILED: "+str(result.get("first_failure") or
                             [k for k,v in result["axes"].items() if v["status"]=="failed"])[:280])
        elif step=="08":
            from judge import regression
            make_request(out,"predict",cfg,plan,adapter=str(code),code_sha256=row["candidate"])
            review=regression(cfg,plan,need("05.ref"),need("06"),out,ctx["reference_sha256"],row["candidate"])
            write(out/"regression.json",review)
            ensure(review["passed"],"REGRESSION_FAILED: "+str(review["first_failure"])[:280])
        else:
            raise Problem("UNIMPLEMENTED_STEP:"+step)


def verify(job,state,g=None,check_assets=True):
    from judge import score, regression
    ctx=basecheck(job,state,check_assets)
    row=gen_of(state,g or state["active"])
    ensure(row["status"]=="PASSED" and set(row["links"])==set(ORDER),"NO_COMPLETE_ACCEPTED_GENERATION")
    linked(job,state,row)
    audit_history(job,state)
    plan=frozen(job,row)
    check_scope(ctx["requirements"],ctx["cfg"],plan)
    r=score(ctx["cfg"],plan,location(job,row,"05.ref"),location(job,row,"06"),
            ctx["reference_sha256"],row["candidate"])
    ensure(r["passed"] and r==read(location(job,row,"07")/"acceptance.json"),"RECOMPUTATION_DIFFERS")
    review=regression(ctx["cfg"],plan,location(job,row,"05.ref"),location(job,row,"06"),
                      location(job,row,"08"),ctx["reference_sha256"],row["candidate"])
    ensure(review["passed"] and review==read(location(job,row,"08")/"regression.json"),"REGRESSION_DIFFERS")
    return r


def recovery(step,error):
    if classify(step,error)=="environment":
        return step if step in ("01","02","R") else "03"
    if step=="R":return "R"
    if any(k in error for k in ["ASSET_CHANGED","ENGINE_CHANGED","SOURCE_WEIGHTS_","REFERENCE_ADAPTER_CHANGED"]):
        return "NEW_JOB"
    if any(k in error for k in ["NPU_UNAVAILABLE","ENVIRONMENT_DRIFT","No space left","out of memory","INSUFFICIENT_DEVICE_MEMORY",
                                "No module named","torch_npu extension"]):
        return "03"
    if "INPUT_DIFF" in error:return "04"
    if step=="05.ref" and "INPUT_DIFF" not in error:return "05.ref"
    if "EXPORT_FIELDS_CHANGED" in error or "DEVICE_MISMATCH" in error:return "05"
    return {"07":"05","05.ref":"04"}.get(step,step)


def decide(job,state,row,ctx):
    row["status"]="PASSED"
    result=verify(job,state,row["g"])
    row["metrics"]=result["axes"]
    row["finished"]=now()
    active=state["active"]
    if active:
        old=verify(job,state,active)
        before=old["axes"]["quality"].get("miou")
        reasons=[]
        if before is not None and result["axes"]["quality"]["miou"]<before:
            reasons.append("已测 mIoU 下降")
        for current, previous in zip(result["records"],old["records"],strict=True):
            if current["errors"]>previous["errors"]:
                reasons.append(f'{current["sample"]}/{current["key"]} 超差元素增加')
                break
        if reasons:
            row.update(rationale="，".join(reasons)+f"。恢复 G{active:03d}。",decision="revert",issue="regression")
            state["status"]="ROLLED_BACK"
            return
    row["rationale"]="冻结判据与全量回归通过。"+("未发现已测质量及超差计数退化。" if active else "")
    row["decision"]="keep"
    state["active"]=row["g"]
    state["status"]="PASSED"


def run(job,state):
    from visualize import publish
    ctx=basecheck(job,state)
    row=gen_of(state)
    ensure(row["status"]=="RUNNING" and state["pending"] is None,"not resumable")
    linked(job,state,row)
    for step in ORDER:
        if step in row["links"]:continue
        out=job/f'g{row["g"]:03d}'/step
        out.mkdir()
        meta=dict(step=step,generation=row["g"],contract=state["root"],started=now(),
                  deps={k:l["sha"] for k,l in row["links"].items()},
                  candidate=row["candidate"] if step in ("04","05","06","07","08") else None)
        key=STEPS[step]["skill"]
        meta.update(skill=key,skill_sha256=ctx["roles"][key],loop=STEPS[step]["loop"])
        state["pending"]=dict(step=step,folder=out.relative_to(job).as_posix(),generation=row["g"])
        save(job,state)
        publish(job,state)
        print(f'G{row["g"]} · {step} / {FLOW_LABEL[step]}',file=sys.stderr,flush=True)
        start=time.monotonic()
        error=None
        try:
            execute(job,state,ctx,row,step,out)
            if step in ("05","06","07","08"):
                basecheck(job,state)
                linked(job,state,row)
        except Exception as e:
            error=f"{type(e).__name__}: {e}"[:700]
            write(out/"failure.txt",traceback.format_exc())
        meta.update(success=not error,finished=now(),elapsed=round(time.monotonic()-start,4),
                    files=inventory(out))
        metrics=None
        review_file={"05":"selftest.json","07":"acceptance.json","08":"regression.json"}.get(step)
        if review_file and (out/review_file).is_file():
            record=read(out/review_file)
            metrics=record.get("vs_reference",record)
            if step=="08":
                row["regression"]={k:record[k] for k in ("compared","identical","same_environment","passed")}
            else:
                row["metrics"]=metrics["axes"]
                row["measurement_stage"]=step
            if record.get("first_failure"):
                row["first_mismatch"]=record["first_failure"]
        if error:
            point=recovery(step,error)
            row["issue"]=classify(step,error,metrics)
            row["rationale"]=(f'保留 G{state["active"]:03d}。' if state["active"] else "尚无通过版本。")+error
            meta["issue"]=row["issue"]
            meta.update(error=error,restart=point)
            row.update(status="FAILED",failure=step,restart=point,error=error,finished=now(),
                       decision="revert" if state["active"] else "repair")
            state["status"]="ROLLED_BACK" if state["active"] else "BLOCKED"
        write(out/"receipt.json",meta)
        link=dict(path=out.relative_to(job).as_posix(),sha=sha(out/"receipt.json"))
        state["events"].append(dict(g=row["g"],step=step,ok=not error,elapsed=meta["elapsed"],**link))
        state["pending"]=None
        if not error:
            row["links"][step]=link
        save(job,state)
        publish(job,state)
        if error:return False
    decide(job,state,row,ctx)
    save(job,state)
    publish(job,state)
    return row["decision"]=="keep"


FLOW_LABEL={k:v["label"] for k,v in STEPS.items()}


def retry(job,state,args):
    ctx=basecheck(job,state)
    prev=gen_of(state)
    ensure(state["pending"] is None,"UNKNOWN_SUBMISSION: reconcile before retry")
    audit_history(job,state)
    ensure(len(state["generations"])<state["limit"],"BUDGET_EXHAUSTED")
    ensure(prev["status"]!="RUNNING","use resume")
    if args.command=="revise":
        ensure(state["active"],"no accepted parent")
        verify(job,state)
        prev=gen_of(state,state["active"])
        point="03"
    else:
        ensure(prev["status"]=="FAILED","repair requires failed generation")
        linked(job,state,prev)
        packet=next_action(state)
        ensure(packet["action"] in {"NEED_CANDIDATE","CHECK_ENVIRONMENT","KEEP_ACCEPTED"},packet["action"])
        ensure(prev.get("issue") not in {"contract","measurement"},"cannot revise a frozen acceptance condition")
        point=prev["restart"]
        ensure(point in ORDER,"start a new job for changed source")
        earliest=next(k for k in ORDER if k not in prev["links"])
        point=ORDER[min(ORDER.index(point),ORDER.index(earliest))]
    code=Path(args.candidate).resolve() if args.candidate else candidate_path(job,prev)
    ensure(code.is_file(),"candidate missing")
    expected=sha(code)
    if args.command=="auto-repair":
        ensure(expected==ctx["fallback_sha256"],"FALLBACK_CHANGED")
    if getattr(args,"expected_sha",None):
        ensure(args.expected_sha==expected,"PLAN_CANDIDATE_CHANGED")
    allow_repeat=(args.command=="repair" and (prev.get("interrupted") or prev.get("issue")=="environment")
                  and not args.candidate)
    ensure(allow_repeat or expected not in {r["candidate"] for r in state["generations"]},
           "NO_CHANGE: candidate already tried")
    if point in ORDER[ORDER.index("03"):]:
        point="03"  # every successor probes the real device and reconstructs inputs
    ensure(args.change and args.change.strip(),"describe change and evidence")
    begin(job,state,code,args.command,args.change,point,prev["g"],getattr(args,"hypothesis",None),expected)
    return run(job,state)


def reconcile(job,state,reason):
    """Never resubmit automatically after an interrupted launcher."""
    pending=state["pending"]
    ensure(pending and reason.strip(),"explicit stop evidence required")
    folder=under(job,pending["folder"])
    if (folder/"worker.json").exists() and not (folder/"exit.json").exists():
        pid=read(folder/"worker.json")["pid"]
        if os.name=="nt":
            import ctypes
            kernel=ctypes.WinDLL("kernel32",use_last_error=True)
            kernel.OpenProcess.restype=ctypes.c_void_p
            handle=kernel.OpenProcess(0x1000,False,pid)
            if handle:
                kernel.CloseHandle(ctypes.c_void_p(handle))
                raise Problem("WORKER_MAY_BE_ALIVE")
            ensure(ctypes.get_last_error()==87,"cannot confirm worker exit")
        else:
            try:os.kill(pid,0)
            except ProcessLookupError:pass
            else:raise Problem("WORKER_MAY_BE_ALIVE")
    row=gen_of(state)
    row.update(status="FAILED",failure=pending["step"],restart=pending["step"],interrupted=True,issue="regression",
               error="interrupted; checked by operator: "+reason,decision="repair",finished=now())
    state["pending"]=None
    state["status"]="ROLLED_BACK" if state["active"] else "BLOCKED"
    if state["active"]:row["decision"]="revert"
    save(job,state)
