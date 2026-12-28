"""Offline HTML. All data comes from the local ledger and its artifacts."""
from html import escape
from common import ROOT, read, write, sha, ensure, VERSION
from rsi import STEPS, FLOW, ROUTES, next_action

STATUS={"PASSED":"已验收","BLOCKED":"待修复","ROLLED_BACK":"已回退","RUNNING":"运行中",
        "keep":"通过","revert":"回退","repair":"未通过","pending":"执行中",
        "unmeasured":"未测","measured":"仅记录","passed":"通过","failed":"未通过"}
ISSUES=dict(environment="环境",input="输入",operator="算子",model="模型",precision="精度",
            quality="业务质量",coverage="输出完整性",regression="回归",contract="契约",measurement="时延门槛")
ACTIONS=dict(COMPLETE="交付复跑通过",REPLAY_FAILED="核查交付包和复跑证据",NEED_CANDIDATE="需新候选",RECONCILE="检查当前执行",RESUME="继续执行",
             KEEP_ACCEPTED="保留已验收版本",VERIFY_AND_EXPORT="复核与交付",STOP_MEASUREMENT="时延门槛未满足",
             STOP_CONTRACT="检查原始依据",CHECK_ENVIRONMENT="检查环境或中断",BUDGET_EXHAUSTED="尝试次数用尽")


def h(value):
    return escape(str(value),quote=True)


def g(num):
    return f"G{num:03d}" if num else "暂无"


def ratio(axis):
    return f'{axis["passed"]} / {axis["checks"]}' if axis.get("checks") else "未测"


def quality(axis):
    return f'{axis["miou"]:.4f} · {STATUS[axis["status"]]}' if "miou" in axis else "未测"


def diff_html(job,row,key):
    path=job/g(row["g"]).lower()/(key+".diff")
    ensure(sha(path)==row[key]["sha256"],"DIFF_CHANGED")
    raw=path.read_text("utf8").strip("\n")
    if not raw:
        return '<p class="muted">代码一致。环境变更另见本轮说明。</p>'
    lines=[]
    for s in raw.splitlines():
        css="plus" if s.startswith("+") else "minus" if s.startswith("-") else ""
        lines.append(f'<span class="{css}">{h(s)}</span>')
    return '<pre>'+"\n".join(lines)+'</pre>'


def timeline(job,state,row,portable):
    i=row["g"]
    links=row["links"]
    events={e["step"]:e for e in state["events"] if e["g"]==i}
    steps=[]
    for k,s in STEPS.items():
        rec=events.get(k)
        css="ok" if k in links else "bad" if k==row.get("failure") else "pending"
        label="通过" if rec and rec["ok"] else "失败" if css=="bad" else "复用" if k in links else "未执行"
        if (state.get("pending") or {}).get("generation")==i and state["pending"]["step"]==k:
            label="执行中"
        path=(rec or links.get(k) or {}).get("path")
        if path and not portable:
            label=f'<a href="{h(path)}/receipt.json">{label}</a>'
        title=f'{s["input"]} → {s["output"]}'
        steps.append(f'<li class="{css}" title="{h(title)}"><small>{h(k)} · {label}</small><b>{h(s["label"])}</b></li>')
    return "<ol>"+"".join(steps)+"</ol>"


def card(title,value,detail):
    return f'<div class="card"><small>{h(title)}</small><strong>{h(value)}</strong><span>{h(detail)}</span></div>'


def round_panel(job,state,row,portable,selected):
    i=row["g"]
    axes=row.get("metrics",{})
    route=ROUTES.get(row.get("issue"),{})
    response=ROUTES.get(row.get("responds_to"),{})
    src=row["source_generation"]
    diff=row["changes"]
    before=state["generations"][src-1].get("metrics",{}) if src else {}
    mismatch=row.get("first_mismatch") or {}
    notes=row.get("rationale",row.get("error","执行中"))
    if row.get("error"):
        reason=ISSUES.get(row.get("issue"),"运行")+"检查未通过"
        if mismatch:
            count=mismatch.get("errors")
            reason=f'首个差异位于 {mismatch.get("sample")} / {mismatch.get("key")}'
            if count is not None:
                reason+=f'，{count:,} 个元素超差'
        elif row.get("issue")=="operator":
            reason="目标路径缺少可运行的算子实现"
        elif "EXPORT_FIELDS_CHANGED" in row["error"]:
            reason="导出字段与冻结清单不一致"
        prior_active=row.get("parent_best")
        notes=reason+"。"+(f"继续采用 {g(prior_active)}。" if prior_active else "本轮没有可交付版本。")
    who=FLOW["skills"].get(response.get("skill"),"初始接入" if not src else "主动修订")
    fault=ISSUES.get(row.get("issue"),"")
    why=(f'循环 {route["loop"]} · {fault} · {FLOW["skills"][route["skill"]]}' if route else
         "全部检查通过" if row["decision"]=="keep" else "运行中")
    stage={"05":"自测","07":"正式验收"}.get(row.get("measurement_stage"),"暂无测量")
    m=axes.get("performance",{}) if row.get("measurement_stage")=="07" else {}
    perf=m.get("forward_ms",{})
    timing=f'{perf["p95"]:.3f} ms · {STATUS[m["status"]]}' if perf else "未测"
    reg=row.get("regression",{})
    summary=card("数值检查",ratio(axes.get("numeric",{})),"前代 "+ratio(before.get("numeric",{})))
    summary+=card("功能检查",ratio(axes.get("functional",{})),"前代 "+ratio(before.get("functional",{})))
    summary+=card("任务 mIoU",quality(axes.get("quality",{})),"前代 "+quality(before.get("quality",{})))
    summary+=card("回归复跑",("通过" if reg.get("passed") else "未通过") if reg else "未完成",
                  f'{reg["identical"]} / {reg["compared"]} 逐字节相同' if reg else "等待完整证据")
    prior=g(src) if src else "原始参考"
    detail=f'<details><summary>查看相对 {prior} 的代码差异　+{diff["added"]}　−{diff["removed"]}</summary>{diff_html(job,row,"changes")}</details>'
    if src:
        detail+=f'<details><summary>查看相对原始参考的全部修改</summary>{diff_html(job,row,"from_reference")}</details>'
    if row.get("error"):
        detail+=f'<details><summary>失败原文与返修依据</summary><p>{h(route.get("hint",""))}</p><pre>{h(row["error"])}</pre></details>'
    return f"""<article id="r{i}" {'hidden' if not selected else ''}>
    <div class="row"><b class="tag">{g(i)}　{h(who)}</b><span class="signal {row["decision"]}">{h(why)}</span></div>
    <h2>{h(row["change"])}</h2>
    <p class="muted">假设　{h(row["hypothesis"])}</p>
    <div class="notice {row["decision"]}"><b>{STATUS[row["decision"]]}　</b>{h(notes)}</div>
    {timeline(job,state,row,portable)}
    <div class="row"><h3>{stage} · 样本 × 字段</h3><small>前向 P95　{h(timing)}</small></div>
    <div class="cards">{summary}</div>{detail}
    <footer>候选 {row["candidate"][:16]}　·　起点 {h(row["point"])}　·　{h(row["created"])}</footer></article>"""


def render(job,state,portable=False):
    ctx=read(job/"contract.json")
    cfg=ctx["cfg"]
    rows=state["generations"]
    active=state["active"]
    selected=rows[-1]["g"]
    chosen=rows[active-1] if active else None
    current=rows[-1]
    packet=next_action(state)
    replay=state.get("replay") or {}
    replayed=replay.get("g")==active and active and replay.get("passed")
    headline=STATUS[state["status"]]
    recipe=cfg["recipe"]
    name={"demo":"道路像素分类 · 合成演练","lraspp":"LR-ASPP · 语义分割",
          "yolop":"YOLOP · 多任务感知","torchscript":"TorchScript"}.get(recipe,"自定义模型")
    if "R" in current["links"] and recipe=="custom":
        name=read(job/current["links"]["R"]["path"]/"freeze.json")["plan"]["name"]
    menu=[]
    panels=[]
    for r in rows:
        i=r["g"]
        label="采用" if i==active else STATUS[r["decision"]]
        parent=g(r["source_generation"]) if r["source_generation"] else "参考"
        topic=ISSUES.get(r.get("issue"),"通过" if r["decision"]=="keep" else "执行中")
        menu.append(f"""<button class="round {r["decision"]}" data-go="{i}" aria-controls="r{i}" aria-pressed="{str(i==selected).lower()}">
        <span class="row"><b>{g(i)} · {topic}</b><em>{label}</em></span><span>{h(r["change"])}</span>
        <small>基于 {parent}　+{r["changes"]["added"]}　−{r["changes"]["removed"]}</small></button>""")
        panels.append(round_panel(job,state,r,portable,i==selected))
    req=ctx["requirements"]
    fields=", ".join(sorted(req["outputs"]))
    scope="外部清单" if req["source"]=="external" else "本次输入目录与内置字段"
    qa=quality((chosen or {}).get("metrics",{}).get("quality",{}))
    stage=(f'交付复跑通过 · {replay["checks"]} 项' if replayed else
           "交付复跑失败" if replay and replay.get("g")==active else "交付复跑待确认")
    limit=cfg.get("max_forward_p95_ms")
    action=stage if active and state["status"] in ("PASSED","ROLLED_BACK") else ACTIONS[packet["action"]]
    basis=cfg["min_iou"]
    change=(chosen or {}).get("from_reference",{})
    baseline=f'+{change.get("added",0)} / −{change.get("removed",0)} 行' if chosen else "暂无通过版本"
    cards=card("当前采用",g(active),baseline)
    cards+=card("尝试次数",f'{len(rows)} / {state["limit"]}',f'{sum(r["decision"]=="revert" for r in rows)} 次回退')
    cards+=card("冻结范围",f'{len(req["samples"])} × {len(req["outputs"])}',"样本 × 输出字段")
    cards+=card("采用版本 · mIoU",qa,"仅合成标签" if recipe=="demo" else ("无独立标注" if not cfg["labels"] else "语义分割标注"))
    routing=[]
    for key,title in FLOW["loops"].items():
        group=[g(r["g"]) for r in rows if str(ROUTES.get(r.get("issue"),{}).get("loop"))==key]
        routing.append(f'<div><b>0{key}　{title}</b><small>{" · ".join(group) if group else "未记录阻塞"}</small></div>')
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>智驾适配 · {h(name)}</title>
    <style>{(ROOT/"dashboard.css").read_text("utf8")}</style></head><body>
    <header><div class="wrap"><div class="row"><b>DRIVING　/　RSI　　{VERSION}</b><span>{h(cfg["target"])}　·　FP32　/　{h(ctx["job_id"][:8])}</span></div>
    <h1>{h(name)}</h1><div class="row"><span class="light">●　{headline}　 /　 {h(action)}</span>
    <span>{scope} · {h(cfg["warmup"])} 次预热 · {h(cfg["repeat"])} 次正式</span></div></div></header>
    <main><div class="cards summary">{cards}</div>
    <h3>阻塞分布 <small>按每轮首个阻塞归类</small></h3><section class="loops">{''.join(routing)}</section>
    <div class="row"><h3>演进记录 <small>选择代次查看假设、实测与代码差异</small></h3>
    {f'<button id="active" data-go="{active}">查看采用版本 ↗</button>' if active else ''}</div>
    <div class="workspace"><nav>{''.join(menu)}</nav><div class="pane">{''.join(panels)}</div></div>
    <details class="scope"><summary>验收范围与未覆盖项　·　{scope}</summary>
    <p>样本　{h(", ".join(req["samples"]))}</p><p>字段　{h(fields)}</p>
    <p>来源　{h(req["basis"])}</p><p>mIoU 下限　{h(basis if basis is not None else "无")}　/　前向 P95 上限　{h(str(limit)+" ms" if limit else "无，耗时仅记录")}</p>
    <p>回归复跑包含重建输入、对照独立参考与正式结果。数值一致仅覆盖本次样本。业务精度未测或仅记录时没有业务达标结论。职责标签表示工作流路由。</p></details>
    <footer>本地实验记录　/　{h(ctx["at"])}　·　{h(stage)}　·　{ctx["engine_sha256"][:16]}</footer></main>
    <script>function choose(id){{
      document.querySelectorAll("article").forEach(a=>a.hidden=a.id!="r"+id);
      document.querySelectorAll(".round").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.go==id)));
      const focus=document.querySelector('.round[aria-pressed=true]');
      if(focus)focus.scrollIntoView({{block:'nearest',inline:'nearest'}});
    }}
    document.querySelectorAll("[data-go]").forEach(b=>b.onclick=()=>choose(b.dataset.go));
    const sel=document.querySelector('.round[aria-pressed=true]'),nav=document.querySelector("nav");
    if(sel){{nav.scrollLeft=sel.offsetLeft-nav.offsetLeft;nav.scrollTop=sel.offsetTop-nav.offsetTop;}}</script></body></html>"""


def publish(job,state):
    write(job/"index.html",render(job,state))
