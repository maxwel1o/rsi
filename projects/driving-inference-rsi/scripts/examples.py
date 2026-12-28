"""Prepare reproducible, hash-checked public samples. Network access is explicit."""
import argparse
from pathlib import Path
import hashlib
import json
import shutil
import time
import urllib.request
from common import ensure,ROOT,under,read,sha,write

FILE=ROOT.parent/"assets/example-files.json"
PIN="807d84b2c7ad03c716d617fe376ef37fca35c15f16400a57385d0d98107c0ec7"


def check(data,rule):
    return len(data)==rule["bytes"] and hashlib.sha256(data).hexdigest()==rule["sha256"]


def acquire(cache,rel,rev,rule):
    if cache is not None:
        f=under(cache,rel)
        data=f.read_bytes()
        if not check(data,rule) and (f.suffix in (".py",".md") or f.name=="LICENSE"):
            data=data.replace(b"\r\n",b"\n")
    else:
        url=("https://raw.githubusercontent.com/hustvl/YOLOP/"+rev+"/"+rel[6:]
             if rel.startswith("yolop/") else "https://download.pytorch.org/models/"+rel)
        for attempt in range(3):
            try:
                req=urllib.request.Request(url,headers={"User-Agent":"driving-inference-rsi/2.0"})
                with urllib.request.urlopen(req,timeout=90) as r:
                    ensure(r.geturl().startswith("https://"),"non-TLS redirect")
                    data=r.read(rule["bytes"]+1)
                break
            except OSError:
                if attempt==2:raise
                time.sleep(attempt+1)
    ensure(check(data,rule),"untrusted or incomplete asset: "+rel)
    return data


def prepare(args):
    ensure(sha(FILE)==PIN,"changed example lock")
    m=read(FILE)
    out=args.out.resolve()
    ensure(not out.is_relative_to(ROOT.parent),"put example assets outside skill")
    if args.cache:
        ensure(not out.is_relative_to(args.cache.resolve()),"put example outside original files")
    out.mkdir(exist_ok=True,parents=True)
    name=args.model
    ensure(args.target=="cpu" or name!="ssdlite","SSDLite sample contract is CPU-only")
    cfg={"schema":1,"job":"job","samples":"yolop/inference/images","target":args.target,
         "recipe":name,"warmup":1,"repeat":3,"threads":3}
    ensure(not (out/"job").exists(),"use a fresh example directory")
    chosen=[]
    for rel,rec in m["files"].items():
        if rel.startswith("yolop/"):
            if name!="yolop" and not (rel.startswith("yolop/inference/images/") or rel in ("yolop/LICENSE","yolop/README.md")):
                continue
        elif not rel.startswith(name+"_") and not (name=="ssdlite" and rel.startswith("ssdlite320_")):
            continue
        path=under(out,rel)
        chosen.append(rel)
        if path.exists():
            ensure(sha(path)==rec["sha256"],"existing file differs, use another destination")
        else:
            raw=acquire(args.cache,rel,m["snapshot"],rec)
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as f:f.write(raw)
        if rel.endswith(".pth"):
            cfg["weights"]=rel
    if name=="yolop":
        cfg["repo"]="yolop"
    if name=="ssdlite":
        cfg.update(recipe="custom",reference="reference.py",candidate="candidate.py",requirements="requirements.json")
        req=read(ROOT.parent/"assets/ssdlite/requirements.json")
        req["samples"]=sorted(Path(f).name for f in chosen if f.startswith("yolop/inference/images/"))
        if (out/"requirements.json").exists():
            ensure(read(out/"requirements.json")==req,"requirements changed")
        else:
            write(out/"requirements.json",req)
        for key in ("reference","candidate"):
            dest=out/cfg[key]
            src=ROOT.parent/"assets/ssdlite"/cfg[key]
            if dest.exists():ensure(sha(dest)==sha(src),"existing adapter changed")
            else:shutil.copyfile(src,dest)
    ensure("weights" in cfg,"example missing checkpoint")
    path=out/"task.json"
    if path.exists():ensure(read(path)==cfg,"existing task differs")
    else:write(path,cfg)
    return dict(status="READY_TO_RUN",model=name,files=len(chosen),task=str(path),
                weights_sha256=sha(out/cfg["weights"]),target=args.target)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--target",required=True)
    p.add_argument("--model",choices=("ssdlite","lraspp","yolop"),required=True)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--download",action="store_true",help="fetch pinned public files via HTTPS")
    g.add_argument("--cache",type=Path,help="offline equivalent using the pinned local layout")
    print(json.dumps(prepare(p.parse_args()),ensure_ascii=False))
