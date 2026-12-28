"""Reproducible local fault injections. Every result is measured by the normal CLI."""
import argparse
from pathlib import Path
import subprocess
import sys
import json

from common import ROOT, read, write, ensure


def invoke(*args, rc=0):
    task=[sys.executable,"-B","-X","utf8",str(ROOT/"drive.py"),*map(str,args)]
    result=subprocess.run(task,stdout=subprocess.PIPE,encoding="utf8")
    ensure(result.returncode==rc,f"expected exit {rc}, got {result.returncode}: {result.stdout}")
    return json.loads(result.stdout.strip().splitlines()[-1])


def exercise(out):
    out=out.resolve()
    ensure(not out.is_relative_to(ROOT.parent),"use a fresh directory outside the skill")
    out.mkdir(parents=True,exist_ok=False)
    job=out/"job"
    source=(ROOT/"recipes/demo.py").read_text("utf8")
    # Deliberately introduce separate faults into the otherwise deterministic exercise.
    first=source.replace("    return lambda x: x@kernel+bias",
                         '    raise NotImplementedError("unsupported operator: projection")')
    second=source.replace("x@kernel+bias","x@kernel")
    third=source.replace("    return dict(scores=raw,mask=",
        '    if cfg["role"]=="predict": return dict(scores=raw)\n    return dict(scores=raw,mask=')
    fourth=source.replace("x@kernel+bias","np.matmul(x,kernel)+bias")
    fifth=fourth.replace("raw.argmax(-1)","raw.argmin(-1)")
    for i,code in enumerate((first,second,third,fourth,fifth),1):
        write(out/f"c{i}.py",code)
    def candidate(i,when,why,change):
        return dict(when=when,candidate=f"c{i}.py",hypothesis=why,change=change)
    plan=out/"plan.json"
    write(plan,dict(schema=1,candidates=[
        candidate(2,"operator","执行阻塞来自缺失的投影算子","用矩阵乘法替换不可用投影"),
        candidate(3,"precision","得分整体偏移来自遗漏偏置","补回偏置，检查新进程输出"),
        candidate(4,"regression","预测分支没有返回完整掩码","统一所有入口的得分和掩码输出")]))
    result=invoke("demo","--job",job,"--candidate",out/"c1.py",
                  "--initial-change","接入缺少投影实现的候选",rc=2)
    ensure(result["next"]["issue"]=="operator","operator fault was not routed")
    result=invoke("loop","--job",job,"--plan",plan)
    ensure(result["active"]==4 and result["attempted"]==[2,3,4],"repair loop did not reach G004")
    result=invoke("revise","--job",job,"--candidate",out/"c5.py",
                  "--hypothesis","验证错误的类别选择会被拦截","--change","反例验证 · 将 argmax 改为 argmin",rc=2)
    ensure(result["active"]==4 and result["status"]=="ROLLED_BACK","incorrect rollback")
    verify=invoke("verify","--job",job)
    invoke("export","--job",job,"--out",out/"delivery")
    result=invoke("replay","--job",job,"--delivery",out/"delivery","--out",out/"external")
    ensure(result["passed"] and result["identical"]==8,"replay did not match")
    from visualize import render
    write(out/"dashboard.html",render(job,read(job/"state.json"),portable=True))
    return dict(synthetic=True,steps=[r.get("issue") or r["decision"] for r in read(job/"state.json")["generations"]],
                active=verify["g"],replay=result,report=str(out/"dashboard.html"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    print(json.dumps(exercise(parser.parse_args().out),ensure_ascii=False))
