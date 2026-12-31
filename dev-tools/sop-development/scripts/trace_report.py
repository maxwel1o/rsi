"""Project the lab ledger into flow-report's optional chart and tables."""
import json

DECISIONS = {"REJECT": "拒绝", "RETEST": "待复测", "STALE": "父版本过期",
             "ACCEPT": "接受", "UNVERIFIED": "待补证", "INVALID": "无效"}
OPS = {"SKIPPED": "未应用", "RESTORED": "副本已恢复", "PROMOTED": "已采纳",
       "QUARANTINED": "隔离待查"}


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(", ", " = "))


def build(trace):
    snap, p = trace["snapshot"], trace["policy"]
    nodes, edges, lanes, tests, actions = [], [], [], [], []
    chart = dict(name="逐轮试验与版本去留", subtitle="合成演练 · 从左到右阅读，点击节点查看证据",
                 nodes=nodes, edges=edges, lanes=lanes)

    def line(stage, tag, boxes):
        i = len(lanes) + 1
        lanes.append([stage, tag, 72 + 132 * i])
        for j, (title, sub, kind, detail) in enumerate(boxes):
            key = f"r{i}n{j}"
            if nodes:
                edge = {"from": nodes[-1]["id"], "to": key}
                if j == 0:
                    y = 72 + 132 * (i - 1)
                    edge.update(ports="bt", style="retry",
                                via=[[1420, y], [270, y]])
                edges.append(edge)
            nodes.append(dict(id=key, lane=i, x=270 + j * 287.5, w=242,
                              title=title, sub=sub, kind=kind, detail=detail))

    groups = " / ".join(p["targets"])
    line("任务", trace["workflow"], [
        ("冻结任务", trace["run"], "terminal", {"协议": p["protocol"], "参考": p["reference"]}),
        ("协调者", "分配研究方向", "role", {a: v["mission"] for a, v in trace["actors"].items()}),
        ("管理器", "就绪后才可试验", "role", {a: v["lease"] for a, v in trace["actors"].items() if "lease" in v} or {"状态": "未就绪"}),
        ("验证岗", f'{p["metric"]} · {p["unit"]} · 档位 {groups}', "role", {"必检": compact(p["required"]), "目标": compact(p["targets"])}),
        ("当前版本", p["initial"], "focus", {"分档顺序": groups})])
    for r in trace["rounds"]:
        key, (old, new) = next(iter(r["change"].items()))
        delta = f"{key}  {compact(old)} → {compact(new)}"
        metrics = r["metrics"]
        for g, m in metrics.items():
            tests.append([r["id"], g, m["before"], m["after"], f'{m["gain_pct"]:+.2f}%', p["targets"][g]])
        state, op = r["decision"], r["operation"]
        verdict = DECISIONS[state]
        if r["reason"] == "failed checks: numeric":
            verdict = "数值精度失败"
        elif r["reason"].startswith("regression: "):
            verdict = "档位 " + r["reason"].split(": ")[1] + " 退化"
        elif state == "RETEST":
            verdict = "收益不足以确认"
        color = "pass" if op == "PROMOTED" else "reject"
        profile = " / ".join(f'{m["after"]:g}' for m in metrics.values()) or "不作收益判断"
        actions.append([r["id"], r["actor"], delta, DECISIONS[state], OPS[op], r["retained"], r["next"]])
        line(r["id"], r["parent"], [
            ("实例 " + r["actor"], r["mission"], "role", {"假设": r["hypothesis"], "证据": r["evidence"]}),
            ("候选变更", delta, "step", {"基于": r["parent"], "提交时有效版本": r["previous"]}),
            (p["metric"] + " · " + p["unit"], profile, "focus", {"档位": groups, "数据": compact(metrics)}),
            (verdict, "恢复副本 · 待复测" if state == "RETEST" and op == "RESTORED" else OPS[op], color,
             {"裁决": DECISIONS[state], "处置": OPS[op], "原因": r["reason"], "检查": compact(r["checks"])}),
            ("保留 " + r["retained"], "隔离待查" if op == "QUARANTINED" else
             ("目标仍有差距" if r.get("missed_targets") else "进入独立复验") if op == "PROMOTED"
             else "版本不变", "focus", {"下一步": r["next"], "上次确认": compact(r["effective"])})])
    status = {"VALIDATE": "待独立复验", "QUARANTINED": "停止并隔离", "CONTINUE": "尚未达标"}[snap["status"]]
    rule = trace["rule_review"]
    line("复盘", "新规则", [
        ("最后确认 " + snap["retained"], status, "terminal", {"配置": compact(snap["last_confirmed"])}),
        ("岗位交接", "核对退出和资源", "step", {a: v["state"] for a, v in trace["actors"].items()}),
        ("决策快照", "代次 " + str(snap["generation"]), "focus", {"状态": status, "阻塞": snap["blocked"] or "无"}),
        ("规则回放", f'节省 {rule["saved"]} 次排队' if rule else "暂停", "step",
         {"候选": rule["candidate"] if rule else "无", "方式": "排队前预检，提交前复查"}),
        ("工作流 " + trace["workflow"], "提案待审" if rule and rule["status"] == "REVIEW_REQUIRED" else "暂缓升级",
         "terminal", {"规则": "当前任务始终使用冻结版本"})])
    sections = [
        dict(title="逐轮裁决与后续动作", text=f'合成数据 · {status}。最后确认的配置为 {compact(snap["last_confirmed"])}。数值容差通过不能推断逐项一致。',
             columns=["轮次", "实例", "提案", "裁决", "处置", "保留", "下一步"], rows=actions),
        dict(title="岗位事件", columns=["顺序", "实例", "操作", "回执与输入", "状态"],
             rows=[[e["seq"], e["actor"], e["event"], compact(e["payload"]), e["state"]]
                   for e in trace["events"] if e["event"] != "trial"])]
    if not actions:
        sections.pop(0)
    if tests:
        sections.append(dict(title=f'{p["metric"]} 配对结果 · {p["unit"]}',
                             text="仅列进入收益判定的数据。收益按每对测量值计算，再取中位数。",
                             columns=["轮次", "档位", "父版本", "候选", "收益", "目标"], rows=tests))
    if rule and rule["cases"]:
        sections.append(dict(title="规则变更试验", text="旧版在提交前检查父版本。新版增加排队前检查。两版的最终裁决均与预期比较，未自动发布。",
            columns=["场景", "父版本", "排队时", "提交时", "预期", "旧版", "新版", "新版排队"],
            rows=[[c[k] for k in ("scene", "parent", "queued_at", "active")] +
                  ["是" if c[k] else "否" for k in ("expected", "old", "new", "queued")]
                  for c in rule["cases"]]))
    return dict(title="SOP 开发 · 探索式 RSI 合成演练", charts=[chart], sections=sections)
