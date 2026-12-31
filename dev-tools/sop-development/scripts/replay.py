"""Replay synthetic paired measurements. Never apply or roll back live changes."""
import json
import sys
from decimal import Decimal
from pathlib import Path
from statistics import median


def number(x, *, allow_zero=False):
    if isinstance(x, bool) or not isinstance(x, (int, float, Decimal)):
        raise ValueError("expected number")
    value = Decimal(str(x))
    if not value.is_finite() or value < 0 or (not allow_zero and not value):
        raise ValueError("expected finite nonnegative threshold or positive measurement")
    return value


def label(x):
    return isinstance(x, str) and bool(x.strip())


def evaluate(p, trial, current, result):
    if not label(trial.get("parent")):
        return "INVALID", "missing parent"
    if trial["parent"] != current:
        return "STALE", "rebase and remeasure"
    if any(trial.get(k) != p[k] for k in ("protocol", "reference")):
        return "INVALID", "incompatible reference or protocol"
    if not label(trial.get("evidence")):
        return "UNVERIFIED", "missing evidence"
    checks = trial.get("checks", {})
    if not isinstance(checks, dict):
        return "INVALID", "malformed checks"
    failed = [k for k in p["required"] if checks.get(k) == "fail"]
    if failed:
        return "REJECT", "failed checks: " + ", ".join(failed)
    missing = [k for k in p["required"] if checks.get(k) != "pass"]
    if missing:
        return "UNVERIFIED", "missing checks: " + ", ".join(missing)

    groups = trial.get("pairs", {})
    if not isinstance(groups, dict) or groups.keys() - p["targets"].keys():
        return "INVALID", "unexpected measurements"
    sign = 1 if p["direction"] == "min" else -1
    noise = number(p["noise_pct"], allow_zero=True)
    minimum = number(p["min_gain_pct"], allow_zero=True)
    regressions, uncertain, missed = [], [], []
    for group, target in p["targets"].items():
        pairs = groups.get(group, [])
        if not isinstance(pairs, list) or any(
            not isinstance(row, list) or len(row) != 2 for row in pairs
        ):
            return "INVALID", "malformed pairs: " + group
        if len(pairs) < p["min_pairs"]:
            return "UNVERIFIED", "insufficient pairs: " + group
        try:
            values = [(number(a), number(b)) for a, b in pairs]
        except ValueError:
            return "INVALID", "bad measurement: " + group
        gain = median(sign * 100 * (a - b) / a for a, b in values)
        after = median(b for _, b in values)
        result["metrics"][group] = {
            "before": float(median(a for a, _ in values)),
            "after": float(after), "gain_pct": float(gain),
        }
        if gain < -noise:
            regressions.append(group)
        elif gain <= noise or gain < minimum:
            uncertain.append(group)
        if sign * (after - number(target)) > 0:
            missed.append(group)
    result["missed_targets"] = missed
    if regressions:
        return "REJECT", "regression: " + ", ".join(regressions)
    if uncertain:
        return "RETEST", "inconclusive: " + ", ".join(uncertain)
    return "ACCEPT", "incremental gain"


def replay(data):
    p = data["policy"]
    if not (all(label(p[k]) for k in ("initial", "reference", "protocol", "metric", "unit"))
            and p["direction"] in ("min", "max")
            and isinstance(p["targets"], dict) and p["targets"]
            and all(label(k) and number(v) for k, v in p["targets"].items())
            and type(p["min_pairs"]) is int and p["min_pairs"] > 0
            and isinstance(p["required"], list) and p["required"]
            and all(label(k) for k in p["required"])):
        raise ValueError("invalid policy")
    for key in ("noise_pct", "min_gain_pct"):
        number(p[key], allow_zero=True)
    current = p["initial"]
    seen, rounds, ready = {current}, [], None
    for trial in data["trials"]:
        key = trial.get("id")
        if not label(key) or key in seen:
            raise ValueError("missing or duplicate trial id")
        seen.add(key)
        result = {k: trial.get(k) for k in ("id", "parent", "checks", "evidence")}
        result["metrics"] = {}
        status, reason = evaluate(p, trial, current, result)
        if status == "ACCEPT":
            current = key
            ready = not result["missed_targets"]
        result.update(decision=status, reason=reason, retained=current)
        rounds.append(result)
    return {"policy": p, "rounds": rounds, "retained": current,
            "ready_for_independent_validation": ready}


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(replay(data), indent=2, ensure_ascii=False, allow_nan=False))
