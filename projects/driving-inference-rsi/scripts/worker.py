"""One local process per functional boundary. Called with a JSON request, no shell."""
from pathlib import Path
import sys
from common import ensure,read,write,sha,digest
from runtime import save_inputs, snapshot, probe


def main(req):
    task=read(req)
    out=Path(req).parent
    op=task["op"]
    cfg=task["cfg"]
    plan=task["plan"]
    if op=="probe":
        probe(cfg,plan,out)
        return
    if op=="judge":
        from judge import score
        root=Path(task["run"])
        result=score(cfg,plan,Path(task["ref"]),root,task["refsha"],task["candsha"])
        write(out/"acceptance.json",result)
        return
    adapter=Path(task["adapter"])
    ensure(sha(adapter)==task["code_sha256"],"ADAPTER_CHANGED")
    if op=="trace":
        from layers import capture
        capture(task,out)
    elif op=="input":
        save_inputs(cfg,adapter,out)
    else:
        ensure(op in ("reference","formal","selftest","predict"),"unknown operation")
        folder=Path(task["inputs"]) if task.get("inputs") else None
        snapshot(cfg,plan,adapter,folder,out,op)
    ensure(sha(adapter)==task["code_sha256"],"ADAPTER_MUTATED")


if __name__=="__main__":
    main(sys.argv[1])
