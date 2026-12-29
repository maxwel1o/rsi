"""Offline state-machine exercise. All changes and receipts are simulated in memory."""
import argparse
import json
from pathlib import Path

from replay import label, replay

ROOT = Path(__file__).resolve().parents[1] / "references"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def review(proposal, current):
    """Compare late and early parent checks with independent expected outcomes."""
    candidate = proposal["candidate"]
    require(label(candidate) and candidate != current, "need a new rule version")
    rows, coverage = [], {}
    for scene, parent, queued_at, active, expected in proposal["cases"]:
        require(all(map(label, (scene, parent, queued_at, active))) and type(expected) is bool,
                "invalid control")
        late = parent == active
        enqueue = parent == queued_at
        early = enqueue and parent == active  # final check remains mandatory
        coverage.setdefault(scene, set()).add(expected)
        rows.append(dict(scene=scene, parent=parent, queued_at=queued_at, active=active, expected=expected,
                         old=late, new=early, queued=enqueue))
    enough = len(coverage) >= 2 and all(len(v) == 2 for v in coverage.values())
    safe = all(r["new"] == r["expected"] == r["old"] for r in rows)
    saved = sum(not r["queued"] for r in rows)
    return dict(proposal=proposal["id"], candidate=candidate, active=current,
                reviewer=proposal["reviewer"], cases=rows, saved=saved,
                status="REVIEW_REQUIRED" if enough and safe and saved else "HOLD")


def simulate(data, scenario, *, read_back=dict):
    """read_back is an optional fault-injection hook, never loaded from JSON."""
    report = replay(data)
    queue = iter(report["rounds"])
    initial = data["policy"]["initial"]
    versions = {initial: dict(scenario["initial_config"])}
    active = initial
    actors, leases, events, rounds = {}, set(), [], []
    blocked = None
    for seq, (op, who, *args) in enumerate(scenario["events"], 1):
        require(label(who), "missing actor")
        actor = actors.get(who, {})
        state = actor.get("state")
        record = dict(seq=seq, event=op, actor=who, payload=args)
        if op == "request":
            role, mission = args
            require(not actor and label(role) and label(mission), "invalid request")
            actor = actors[who] = dict(role=role, mission=mission, state="REQUESTED")
        elif op == "ready":
            lease, = args
            require(state == "REQUESTED" and label(lease) and lease not in leases,
                    "unexpected start or reused lease")
            leases.add(lease)
            actor.update(state="ACTIVE", lease=lease)
        elif op == "drain":
            handoff, = args
            require(state == "ACTIVE" and label(handoff), "missing handoff")
            actor.update(state="DRAINING", handoff=handoff)
        elif op == "release":
            lease, exited, idle = args
            require(state == "DRAINING" and lease == actor["lease"], "wrong release")
            if exited is True and idle is True:
                actor["state"] = "RELEASED"
            else:
                actor["state"] = "QUARANTINED"
                blocked = "resource release unconfirmed"
        elif op == "trial":
            key, hypothesis, option, value, action = args
            require(state == "ACTIVE", "worker not active")
            row = next(queue, None)
            require(row and key == row["id"], "out-of-order trial")
            require(label(hypothesis) and label(action), "missing context")
            parent = versions.get(row["parent"])
            require(parent is not None and option in parent, "unknown version or option")
            old = parent[option]
            require(type(old) is type(value) and old != value, "invalid change")
            row.update(seq=seq, actor=who, mission=actor["mission"], hypothesis=hypothesis,
                       change={option: [old, value]}, previous=active, next=action)
            if row["decision"] == "STALE":
                row["operation"] = "SKIPPED"
            else:
                # One isolated copy per trial. No shared state is changed until readback.
                require(row["parent"] == active, "stale write")
                workspace = {**parent, option: value}
                accept = row["decision"] == "ACCEPT"
                if not accept:
                    workspace = parent.copy()
                expected = {**parent, option: value} if accept else parent
                try:
                    actual = read_back(workspace.copy())
                    confirmed = (isinstance(actual, dict) and actual.keys() == expected.keys()
                                 and all(type(actual[k]) is type(v) and actual[k] == v
                                         for k, v in expected.items()))
                except OSError:
                    confirmed = False
                if not confirmed:
                    actor["state"] = row["operation"] = "QUARANTINED"
                    blocked = "readback mismatch"
                    row["next"] = "隔离现场，核实实际状态"
                elif accept:
                    versions[key] = workspace
                    active = key
                    row["operation"] = "PROMOTED"
                else:
                    row["operation"] = "RESTORED"
            row.update(retained=active, effective=versions[active].copy())
            rounds.append(row)
        else:
            raise ValueError("unknown event")
        events.append({**record, "state": actor["state"]})
        if blocked:
            break
    if not blocked:
        require(rounds and next(queue, None) is None, "incomplete trial log")
        require(all(a["state"] == "RELEASED" for a in actors.values()), "open actor")
    accepted = next((r for r in reversed(rounds) if r["id"] == active), None)
    status = ("QUARANTINED" if blocked else "VALIDATE" if accepted and
              not accepted["missed_targets"] else "CONTINUE")
    snapshot = dict(run=scenario["run"], workflow=scenario["workflow"],
                    generation=len(events), status=status, blocked=blocked,
                    retained=active, last_confirmed=versions[active],
                    missed=accepted["missed_targets"] if accepted else None,
                    outcomes=[{k: r[k] for k in ("id", "actor", "change", "decision", "reason", "operation",
                                                 "next", "evidence")} for r in rounds])
    return dict(run=scenario["run"], workflow=scenario["workflow"], policy=data["policy"],
                actors=actors, events=events, rounds=rounds, snapshot=snapshot,
                rule_review=None if blocked else review(scenario["proposal"], scenario["workflow"]))


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "demo.json")
    parser.add_argument("--scenario", type=Path, default=ROOT / "scenario.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    from trace_report import build
    result = simulate(load(args.data), load(args.scenario))
    args.out.mkdir(parents=True, exist_ok=True)
    for name, obj in [("trace", result), ("snapshot", result["snapshot"]),
                      ("flow", build(result))]:
        (args.out / (name + ".json")).write_text(
            json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")
