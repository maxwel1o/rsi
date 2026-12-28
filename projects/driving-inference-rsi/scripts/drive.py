#!/usr/bin/env python3
"""Local single-agent model migration and an unmodified Q41 expert handoff."""
import argparse
import json
import shutil
import sys
from pathlib import Path

from common import (BUILTIN, ROOT, VERSION, Problem, digest, engine, ensure, exclusive, expert,
                    inventory, module, now, policy, read, sha, source_inventory, write)
from pipeline import (basecheck, candidate_path, create, frozen, gen_of, linked, location,
                      make_request, read_state, reconcile, resolve_samples, retry, run, save, verify)
from visualize import publish
from rsi import FLOW, next_action, loop, audit_history


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=VERSION)
    sub=p.add_subparsers(dest="command",required=True)
    def cmd(n):
        a=sub.add_parser(n)
        a.add_argument("--job",required=True,type=Path)
        return a
    sub.add_parser("workflow",help="show SOP, skill routing and input/output contracts")
    cmd("next")
    cmd("loop").add_argument("--plan",required=True,type=Path)
    a=sub.add_parser("task",help="run a local JSON task with paths relative to the task file")
    a.add_argument("--file",required=True,type=Path)
    a=sub.add_parser("inspect",help="static source scan, no model code executed")
    a.add_argument("--repo",type=Path,required=True)
    a.add_argument("--out",type=Path)
    a=cmd("diagnose")
    a.add_argument("--generation",type=int)
    a=cmd("trace")
    a.add_argument("--generation",type=int)
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--sample",type=int,default=0)
    a.add_argument("--pattern",default=".*",help="regular expression over named_modules")
    a.add_argument("--atol",type=float,default=1e-4)
    a.add_argument("--rtol",type=float,default=1e-4)
    a.add_argument("--limit-mb",type=int,default=128)
    cmd("learn").add_argument("--out",type=Path,required=True)
    cmd("suggest").add_argument("--from-dir",type=Path,required=True)
    for name in ("run","demo"):
        a=cmd(name)
        if name=="run":
            a.add_argument("--recipe",choices=BUILTIN+("custom",),required=True)
            a.add_argument("--weights",required=True)
            a.add_argument("--samples",required=True)
            a.add_argument("--target",required=True)
            a.add_argument("--repo")
            a.add_argument("--npu-memory-fraction",type=float,help="optional process allocator cap in (0,1]")
            a.add_argument("--min-free-mib",type=int,help="minimum free device memory before each model load")
            a.add_argument("--reference",help="trusted CPU adapter with describe()")
            a.add_argument("--options",help="JSON options for a custom adapter")
            a.add_argument("--labels",help="directory of STEM.npy semantic masks")
            a.add_argument("--quality-key",default="mask")
            a.add_argument("--ignore-label",type=int)
            a.add_argument("--min-iou",type=float)
        a.add_argument("--max-generations",type=int,default=FLOW["default_max_generations"])
        a.add_argument("--requirements",type=Path,help="independent sample IDs and consumer rules, mandatory for custom")
        a.add_argument("--initial-change",default="首次接入并核对原始行为")
        a.add_argument("--candidate",help="trusted candidate adapter")
        a.add_argument("--fallback",help="one pre-authorized alternative after an adapter failure")
        a.add_argument("--warmup",type=int,default=1)
        a.add_argument("--repeat",type=int,default=3)
        a.add_argument("--max-forward-p95-ms",type=float)
        a.add_argument("--threads",type=int,default=3)
        a.add_argument("--timeout",type=int,default=1800,help="local worker timeout in seconds")
    for name in ("repair","revise"):
        a=cmd(name)
        a.add_argument("--candidate",required=name=="revise")
        a.add_argument("--hypothesis",help="suspected cause and expected observable change")
        a.add_argument("--change",required=True,help="what changed and why")
    cmd("reconcile").add_argument("--stop-evidence",required=True)
    cmd("status")
    cmd("resume")
    cmd("verify").add_argument("--generation",type=int)
    cmd("report")
    cmd("export").add_argument("--out",required=True,type=Path)
    a=cmd("replay")
    a.add_argument("--out",required=True,type=Path)
    a.add_argument("--delivery",required=True,type=Path)
    a=sub.add_parser("predict")
    a.add_argument("--delivery",required=True,type=Path)
    a.add_argument("--weights",required=True)
    a.add_argument("--samples",required=True)
    a.add_argument("--repo")
    a.add_argument("--out",required=True,type=Path)
    a=sub.add_parser("expert")
    a.add_argument("--out",required=True,type=Path)
    a.add_argument("--step-input",type=Path)
    return p


def summary(job,state):
    row=gen_of(state)
    return dict(mode="standalone",job=str(job),status=state["status"],generation=row["g"],
                active=state["active"],decision=row["decision"],pending=state["pending"],
                steps=list(k for k in row["links"] if k!="05.ref"),error=row.get("error"),
                restart=row.get("restart"),report=str(job/"index.html"),
                axes=row.get("metrics"),stage=row.get("measurement_stage"),next=next_action(state),
                replay=state.get("replay") if state.get("replay",{}).get("g")==state["active"] else None)


def deliver(job,state,out):
    ensure(not state["pending"] and state["status"]!="RUNNING","pending generation")
    ensure(state["active"] is not None,"cannot export without an accepted candidate")
    result=verify(job,state,state["active"])
    ctx=basecheck(job,state)
    row=gen_of(state,state["active"])
    cfg=ctx["cfg"].copy()
    src=ctx["assets"]
    for k in ("samples","weights","repo","labels","sample_root"):
        cfg.pop(k,None)
    out=out.resolve()
    ensure(not out.is_relative_to(ROOT.parent) and not out.is_relative_to(job),
           "put the exported bundle outside both skill and job")
    out.mkdir(parents=True,exist_ok=False)
    shutil.copytree(ROOT.parent,out/"skill",ignore=shutil.ignore_patterns("__pycache__","*.pyc",".git"))
    shutil.copyfile(candidate_path(job,row),out/"candidate.py")
    shutil.copyfile(job/"reference.py",out/"reference.py")
    publish(job,state)
    from visualize import render
    write(out/"history.html",render(job,state,portable=True))
    write(out/"acceptance.json",result)
    write(out/"requirements.json",ctx["requirements"])
    shutil.copyfile(location(job,row,"08")/"regression.json",out/"regression.json")
    shutil.copyfile(candidate_path(job,row).parent/"from_reference.diff",out/"adaptation.diff")
    write(out/"deployment.json",dict(schema=1,job=ctx["job_id"],g=row["g"],candidate=row["candidate"],
          engine=ctx["engine_sha256"],cfg=cfg,recipe=ctx["cfg"]["recipe"],plan=frozen(job,row),
          source=src["source"],weights_sha256=src["weights"]["sha256"],device=ctx["cfg"]["target"],
          accepted=sorted(row["links"]),input_receipt=row["links"]["04"]["sha"],
          run_receipt=row["links"]["06"]["sha"],acceptance_receipt=row["links"]["07"]["sha"],regression_receipt=row["links"]["08"]["sha"]))
    repo_arg=" --repo REPO" if ctx["cfg"]["repo"] else ""
    command="python -B skill/scripts/drive.py predict --delivery . --weights WEIGHTS --samples INPUTS"+repo_arg+" --out NEW_OUTPUT"
    write(out/"RUN.md","# 运行已验收的候选\n\n在本目录运行下列命令。用实际路径替换大写参数。新输出目录须在交付包外。\n\n"+command.replace("NEW_OUTPUT","../NEW_OUTPUT")+
          "\n\n沿用验收时的设备、精度、预热和次数。需自行提供原权重和适配环境。预测仅生成结果与计时，新样本须重新建立参考并验收。大型资产未打包。\n")
    manifest=inventory(out)
    write(out/"manifest.json",manifest)
    return dict(status="EXPORTED",generation=row["g"],out=str(out),manifest_sha256=sha(out/"manifest.json"))


def predict(args):
    p=args.delivery.resolve()
    out=args.out.resolve()
    ensure(not out.is_relative_to(p),"prediction output must be outside delivery")
    files=inventory(p)
    files.pop("manifest.json",None)
    ensure(read(p/"manifest.json")==files,"DELIVERY_CHANGED")
    d=read(p/"deployment.json")
    ensure(engine()==d["engine"] and sha(p/"candidate.py")==d["candidate"],"CODE_CHANGED")
    ensure(sha(args.weights)==d["weights_sha256"],"WEIGHTS_CHANGED")
    repo=str(Path(args.repo).resolve()) if args.repo else None
    ensure(source_inventory(repo)==d["source"],"REPOSITORY_CHANGED")
    samples=resolve_samples(args.samples,d["recipe"])
    cfg=dict(d["cfg"],weights=str(Path(args.weights).resolve()),repo=repo,samples=samples)
    out.mkdir(parents=True,exist_ok=False)
    make_request(out,"predict",cfg,policy(d["plan"]),adapter=str(p/"candidate.py"),code_sha256=d["candidate"])
    return dict(status="PREDICTED",accepted=False,generation=d["g"],samples=len(samples),out=str(out))


def from_file(file):
    doc=read(file)
    ensure(type(doc) is dict and type(doc.get("schema")) is int and doc.pop("schema")==1,
           "expected local task schema 1")
    paths=set("job weights samples repo reference candidate labels options fallback requirements".split())
    numbers=set("threads warmup repeat timeout ignore_label min_free_mib max_generations".split())
    floats=set("min_iou max_forward_p95_ms npu_memory_fraction".split())
    words=set("target recipe quality_key initial_change".split())
    ensure(set(doc)<=paths|numbers|floats|words,"unknown task field")
    argv=["run"]
    for k,v in doc.items():
        if k in paths|words:
            ensure(type(v) is str and v.strip(),f"nonempty text required for {k}")
        if k in numbers:ensure(type(v) is int,f"integer required for {k}")
        if k in floats:ensure(type(v) in (int,float),f"number required for {k}")
        if k in paths:v=(file.resolve().parent/v).resolve()
        argv.append("--"+k.replace("_","-")+"="+str(v))
    return cli().parse_args(argv)


def outside(out,job=None):
    path=out.resolve()
    ensure(not path.exists() and not path.is_relative_to(ROOT.parent) and
           (job is None or not path.is_relative_to(job)),"choose a fresh output file outside job and skill")
    return path


def main(args):
    if args.command=="task":
        args=from_file(args.file)
    cmd=args.command
    if cmd=="workflow":
        return FLOW,0
    if cmd=="inspect":
        from review import inspect
        result=inspect(args.repo)
        if args.out:
            file=outside(args.out)
            ensure(not file.is_relative_to(args.repo.resolve()),"put inspection outside source tree")
            write(file,result)
        return result,0
    if cmd=="expert":
        return expert(args.out,args.step_input),0
    if cmd=="predict":
        return predict(args),0
    job=args.job.resolve()
    ensure(not job.is_relative_to(ROOT.parent),"place job outside skill")
    if cmd=="status":
        return summary(job,read_state(job)),0
    ensure(cmd in ("run","demo") or job.is_dir(),"unknown job")
    with exclusive(job):
        if cmd in ("run","demo"):
            if cmd=="demo":
                path=job.parent/(job.name+"-fixtures")
                ensure(not path.exists(),"demo fixtures already exist; use a new job directory")
                from recipes.demo import create as generate
                generate(path)
                vars(args).update(recipe="demo",weights=path/"linear.npz",samples=path/"samples",
                                  repo=None,reference=None,options=None,labels=path/"labels",target="cpu",
                                  quality_key="mask",min_iou=1.,ignore_label=None)
            state=create(job,args)
            passed=run(job,state)
            if (not passed and args.fallback and next_action(state)["action"]=="NEED_CANDIDATE"
                    and sha(args.fallback)!=gen_of(state)["candidate"]):
                passed=retry(job,state,argparse.Namespace(command="auto-repair",
                    candidate=args.fallback,change="预先声明的备选实现。原故障见上一代回执。"))
        else:
            state=read_state(job)
            if hasattr(args,"generation") and args.generation is not None:
                ensure(1<=args.generation<=len(state["generations"]),"invalid generation")
            if cmd in ("next","loop"):
                basecheck(job,state)
                audit_history(job,state)
                packet=next_action(state)
                if packet["action"]=="COMPLETE":
                    receipt=state["replay"]
                    verify(job,state)
                    pkg=Path(receipt["delivery"])
                    files=inventory(pkg)
                    manifest=files.pop("manifest.json",None)
                    ensure(manifest==receipt["manifest_sha256"] and files==read(pkg/"manifest.json"),
                           "DELIVERY_CHANGED")
                    ensure(sha(receipt["report"])==receipt["report_sha256"],"REPLAY_RECEIPT_CHANGED")
                if cmd=="next":
                    return packet,0
            if cmd=="loop":
                attempted,stop=loop(job,state,args.plan)
                return dict(summary(job,state),attempted=attempted,stop=stop),0 if stop in (
                    "VERIFY_AND_EXPORT","KEEP_ACCEPTED","COMPLETE") else 2
            if cmd in ("diagnose","trace","learn","suggest"):
                import review
                if cmd=="diagnose":
                    return review.triage(job,state,gen_of(state,args.generation)),0
                if cmd=="learn":
                    out=outside(args.out,job)
                    rec=review.learn(job,state)
                    write(out,rec)
                    return dict(status="SAVED_ADVISORY",path=str(out),sha256=rec["sha256"]),0
                if cmd=="suggest":
                    ensure(args.from_dir.is_dir(),"observation directory not found")
                    return review.suggest(job,state,args.from_dir),0
                return review.trace(job,state,args.out,args.sample,args.pattern,args.atol,args.rtol,
                                    args.limit_mb,args.generation),0
            if cmd=="report":
                basecheck(job,state)
                audit_history(job,state)
                for row in state["generations"]:
                    linked(job,state,row)
                publish(job,state)
                return summary(job,state),0
            if cmd=="verify":
                ensure(args.generation or state["active"],"no accepted candidate")
                result=verify(job,state,args.generation)
                return dict(status="VERIFIED",g=args.generation or state["active"],axes=result["axes"],
                            device=result["device"],samples=result["samples"]),0
            if cmd=="export":
                return deliver(job,state,args.out),0
            if cmd=="replay":
                from replay import reproduce
                ensure(state["status"] in ("PASSED","ROLLED_BACK"),"pending generation")
                try:
                    result=reproduce(job,state,args.delivery,args.out)
                except Exception as exc:
                    state["replay"]=dict(g=state["active"],passed=False,status="REPLAY_ERROR",
                                         error=str(exc)[:400],created=now())
                    save(job,state)
                    publish(job,state)
                    raise
                result["delivery"]=str(args.delivery.resolve())
                result["report_sha256"]=sha(result["report"])
                state["replay"]=result
                save(job,state)
                publish(job,state)
                return result,0 if result["passed"] else 2
            if cmd=="resume":
                if state["pending"]:
                    raise Problem("UNKNOWN_SUBMISSION: check original worker, then reconcile")
                if state["status"] in ("PASSED","ROLLED_BACK"):
                    verify(job,state)
                    return summary(job,state),0
                ensure(state["status"]=="RUNNING","use repair with a specific change")
                passed=run(job,state)
            elif cmd=="reconcile":
                reconcile(job,state,args.stop_evidence)
                publish(job,state)
                return summary(job,state),0
            else:
                passed=retry(job,state,args)
        return summary(job,state),0 if passed else 2


if __name__=="__main__":
    try:
        answer,rc=main(cli().parse_args())
        print(json.dumps(answer,ensure_ascii=False,allow_nan=False))
    except (Exception,KeyboardInterrupt) as exc:
        print(json.dumps(dict(status="ERROR",error=f"{type(exc).__name__}: {exc}"),ensure_ascii=False),
              file=sys.stderr)
        rc=3
    sys.exit(rc)
