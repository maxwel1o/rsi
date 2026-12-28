"""Run an exported release and check the original test inputs. No new acceptance is issued."""
from pathlib import Path
import sys
import subprocess
import json
from common import (read,write,ensure,inventory,ROOT,sha,engine,now)
from pipeline import (verify,basecheck,gen_of,frozen,location,resolve_samples)
from judge import regression


def reproduce(job,state,delivery,out):
    ctx=basecheck(job,state)
    cfg=ctx["cfg"]
    ensure(state["active"] and not state["pending"],"need an accepted idle job")
    row=gen_of(state,state["active"])
    accepted=verify(job,state,row["g"])
    plan=frozen(job,row)
    delivery=delivery.resolve()
    out=out.resolve()
    ensure(not any(out.is_relative_to(p) for p in (delivery,job,ROOT.parent)),"use an independent replay directory")
    allfiles=inventory(delivery)
    allfiles.pop("manifest.json",None)
    ensure(allfiles==read(delivery/"manifest.json"),"DELIVERY_CHANGED")
    d=read(delivery/"deployment.json")
    public={k:v for k,v in cfg.items() if k not in {"samples","weights","repo","labels","sample_root"}}
    ensure(d["cfg"]==public and d["device"]==cfg["target"] and d["recipe"]==cfg["recipe"]
           and d["regression_receipt"]==row["links"]["08"]["sha"]
           and sha(delivery/"reference.py")==ctx["reference_sha256"]
           and read(delivery/"acceptance.json")==accepted
           and read(delivery/"requirements.json")==ctx["requirements"]
           and sha(delivery/"regression.json")==sha(location(job,row,"08")/"regression.json")
           and sha(delivery/"adaptation.diff")==row["from_reference"]["sha256"],"DELIVERY_CONTRACT_CHANGED")
    ensure(d["job"]==ctx["job_id"] and d["g"]==row["g"] and d["engine"]==engine()
           and d["candidate"]==sha(delivery/"candidate.py")==row["candidate"]
           and d["acceptance_receipt"]==row["links"]["07"]["sha"] and d["plan"]==plan,
           "DELIVERY_NOT_ACTIVE")
    code=delivery/"skill/scripts"
    ensure(inventory(code)==inventory(ROOT),"REPLAY_RUNNER_DIFFERS")
    sample=Path(cfg["samples"][0])
    if len(cfg["samples"])>1:
        sample=sample.parent
    ensure(resolve_samples(sample,cfg["recipe"])==cfg["samples"],"SAMPLE_SET_CHANGED")
    out.mkdir(parents=True,exist_ok=False)
    folder=out/"predictions"
    cmd=[sys.executable,"-B","-X","utf8",str(code/"drive.py"),"predict","--delivery",str(delivery),
         "--out",str(folder),"--weights",cfg["weights"],"--samples",str(sample)]
    if cfg["repo"]:
        cmd+=["--repo",cfg["repo"]]
    proc=subprocess.run(cmd,stdin=subprocess.DEVNULL,cwd=out,capture_output=True,encoding="utf8",errors="replace")
    write(out/"replay.log",proc.stdout+"\n"+proc.stderr)
    ensure(proc.returncode==0,"independent prediction failed, see replay.log")
    ensure(json.loads(proc.stdout.strip().splitlines()[-1])["status"]=="PREDICTED","missing prediction receipt")
    basecheck(job,state)
    review=regression(cfg,plan,location(job,row,"05.ref"),location(job,row,"06"),folder,
                      ctx["reference_sha256"],row["candidate"])
    check=review["vs_reference"]
    records=review["records"]
    same_env=review["same_environment"]
    ok=review["passed"]
    result=dict(status="REPRODUCED" if ok else "REPLAY_DIFFERED",passed=ok,g=row["g"],created=now(),
                samples=len(cfg["samples"]),checks=len(records),identical=sum(r["exact"] for r in records),
                reference_agreement=check["passed"],same_environment=same_env,device=check["device"]["device"],
                acceptance_receipt=d["acceptance_receipt"],manifest_sha256=sha(delivery/"manifest.json"),
                report=str(out/"replay.json"),new_acceptance=False)
    write(out/"replay.json",dict(**result,records=records,vs_reference=check))
    return result
