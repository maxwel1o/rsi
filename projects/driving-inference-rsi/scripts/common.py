"""Local file contracts shared by the orchestrator, isolated workers and verifier."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from contextlib import contextmanager
import zipfile

ROOT = Path(__file__).resolve().parent
ASSET = ROOT.parent / "assets" / "q41.zip"
Q41 = "2d31c0d714602628686c89574f2af510bd31efc1f9d7ec8f6607c688a22ef53b"
FLOW = ["baseline-inspection", "assessment", "criteria-review", "preparation",
        "input-adaptation", "model-adaptation", "inference-run", "acceptance"]
ABBR = ["01", "02", "R", "03", "04", "05", "06", "07"]
ROLES = dict(zip(ABBR, ["prepare", "assess", "criteria-review", "prepare",
                         "data", "adapt", "run", "accept"]))
CN = dict(zip(ABBR, ["基线盘点", "适配评估", "判据评审", "资源准备",
                      "输入适配", "模型适配", "正式推理", "独立验收"]))
VERSION = "2.0.0"
BUILTIN = ("lraspp", "yolop", "torchscript", "demo")
KEY = re.compile(r"[a-zA-Z][a-zA-Z0-9_.-]{0,120}\Z")


class Problem(ValueError):
    pass


def ensure(condition, message):
    if not condition:
        raise Problem(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf8")


def digest(v):
    return hashlib.sha256(canonical(v)).hexdigest()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(4194304), b""):
            h.update(chunk)
    return h.hexdigest()


def strict_dict(pairs):
    d = {}
    for k, v in pairs:
        ensure(k not in d, f"duplicate JSON key: {k}")
        d[k] = v
    return d


def read(path):
    obj = json.loads(Path(path).read_text("utf-8-sig"), object_pairs_hook=strict_dict)
    canonical(obj)
    return obj


def write(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = obj.encode("utf8") if isinstance(obj, str) else canonical(obj) + b"\n"
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def under(base, sub):
    ensure(isinstance(sub, str) and sub and not Path(sub).is_absolute(), "relative path required")
    dest = (Path(base) / sub).resolve()
    ensure(dest.is_relative_to(Path(base).resolve()), "path escapes work tree")
    return dest


def inventory(folder):
    folder = Path(folder)
    pairs = {}
    for path in sorted(folder.rglob("*")):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        ensure(not path.is_symlink() and path.resolve().is_relative_to(folder.resolve()),
               f"unsupported link: {path.name}")
        if path.is_file():
            pairs[path.relative_to(folder).as_posix()] = sha(path)
    return pairs


def engine():
    base = ROOT.parent
    return digest(dict(code=inventory(ROOT), q41=sha(ASSET), schema=VERSION,
                       entry=sha(base/"SKILL.md"), sop=inventory(base/"sop"),
                       skills=inventory(base/"skills"), references=inventory(base/"references")))


def q41():
    ensure(ASSET.is_file() and sha(ASSET) == Q41, "Q41_BUNDLE_CHANGED")
    with zipfile.ZipFile(ASSET) as z:
        paths = sorted((ROOT / "q41").glob("*.py"))
        ensure({p.name for p in paths} == {"acceptance_common.py", "compare_arrays.py","array_views.py","driving_run_metadata.py"}, "Q41_VERIFIER_MISSING")
        for path in paths:
            data = z.read("skills/driving-inference-accept/scripts/" + path.name)
            ensure(data == path.read_bytes(), "Q41_SOURCE_DRIFT:" + path.name)
        return {key: hashlib.sha256(z.read(f"skills/driving-inference-{key}/SKILL.md")).hexdigest()
                for key in set(ROLES.values())}


def expert(dest, step_input=None):
    """Deliver pristine assets to an existing runtime, never manufacture runtime receipts."""
    q41()
    dest = Path(dest).resolve()
    ensure(not dest.is_relative_to(ROOT.parent), "choose a directory outside the skill")
    step = None
    if step_input:
        step = read(step_input)["identity"]["step_id"]
        if step.startswith("criteria-review-"):
            step = "criteria-review"
        ensure(step in FLOW, "unknown expert step")
    dest.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(ASSET) as z:
        files = z.namelist()
        for name in files:
            path = under(dest, name)
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(z.read(name))
    result = dict(mode="expert", status="HANDOFF_ONLY", executed=False, workflow="2.2.0",
                  files=len(files), root=str(dest), bundle_sha256=Q41)
    if step:
        key = ROLES[ABBR[FLOW.index(step)]]
        result["entry"] = f"skills/driving-inference-{key}/SKILL.md"
    return result


@contextmanager
def exclusive(job):
    """Process lock, released by the OS on crash. A stale file is not a live worker."""
    job.mkdir(parents=True, exist_ok=True)
    f = (job / ".lock").open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            if f.tell() == 0:
                f.write(b"\0")
                f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as ex:
        f.close()
        raise Problem("JOB_IN_USE: observe with status, do not submit twice") from ex
    try:
        yield
    finally:
        f.close()


def module(path):
    path = Path(path)
    spec = importlib.util.spec_from_file_location("drive_adapter_" + sha(path)[:14], path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def source_inventory(repo):
    if not repo:
        return {}
    root = Path(repo)
    ensure(root.is_dir(), "missing repo")
    files = {}
    skip = {".git", ".venv", "node_modules", "__pycache__", ".mypy_cache", ".pytest_cache"}
    def fail(exc):
        raise exc
    for b, dirs, names in os.walk(root, onerror=fail):
        dirs[:] = sorted(k for k in dirs if k not in skip)
        ensure(not any((Path(b)/k).is_symlink() for k in dirs), "source directory symlink")
        for n in sorted(names):
            if n in {"formal_run.py", "formal-run.sh", "formal-run-g2.sh", "run_formal.sh"}:
                continue
            p = Path(b) / n
            if p.suffix.lower() not in {".py", ".json", ".yaml", ".yml", ".toml", ".cpp", ".c", ".so", ".h", ".cfg", ".cu"}:
                continue
            ensure(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()), "source link")
            files[p.relative_to(root).as_posix()] = sha(p)
    return files


def item(path):
    path = Path(path).resolve()
    ensure(path.is_file() and path.stat().st_size > 0, "missing or empty asset: " + str(path))
    return dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path))


def validate_item(row):
    ensure(Path(row["path"]).is_file() and item(row["path"]) == row,
           "ASSET_CHANGED:" + Path(row["path"]).name)


def freeze_inputs(cfg):
    return {"weights":item(cfg["weights"]),
            "samples":[item(p) for p in cfg["samples"]],
            "labels":[item(p) for p in cfg.get("labels", [])],
            "source":source_inventory(cfg["repo"])}


def sample_names(cfg):
    return [Path(p).name for p in cfg["samples"]]


def policy(plan):
    """The only supported error-count policy is a nonnegative integer upper bound."""
    ensure(type(plan) is dict, "expected plan")
    ensure(set(plan) == {"schema", "name", "engine", "layout_in", "outputs", "basis"}, "PLAN_FIELDS_INVALID")
    ensure(type(plan["schema"]) is int and plan["schema"] == 1 and plan["engine"] in {"torch","numpy"}, "bad plan schema/engine")
    ensure(isinstance(plan["name"],str) and plan["name"].strip() and isinstance(plan["basis"],str)
           and plan["basis"].strip(), "plan needs name and basis")
    ensure(type(plan["layout_in"]) is str and plan["layout_in"].strip(), "expected input layout")
    outputs = plan["outputs"]
    ensure(type(outputs) is dict and 0 < len(outputs) <= 128, "OUTPUT_COUNT")
    kinds = set()
    for key, rule in outputs.items():
        ensure(isinstance(key,str) and KEY.fullmatch(key) and key not in {"file","allow_pickle"}, "invalid field")
        ensure(type(rule) is dict and rule.get("kind") in {"continuous","discrete"}, "unknown comparison kind")
        cont = rule["kind"] == "continuous"
        kinds.add(rule["kind"])
        expected = {"kind","layout","dtype","max_errors"}
        if cont:
            expected |= {"atol","rtol"}
        ensure(set(rule)==expected, "UNEXPECTED_COMPARISON_FIELDS:" + key)
        ensure(type(rule["layout"]) is str and all(v.strip() for v in rule["layout"].split(",")) and len(rule["layout"])<256, "invalid layout")
        ensure(type(rule["max_errors"]) is int and rule["max_errors"] >= 0, "COUNT_MUST_BE_NONNEGATIVE_INTEGER")
        if cont:
            ensure(all(number(rule[x]) and rule[x] >= 0 for x in ("atol","rtol")), "bad tolerance")
            ensure(rule["dtype"] in ("float16","float32","float64"), "floating dtype expected")
        else:
            ensure(rule["dtype"] in ("int8","uint8","int16","uint16","int32","int64","bool","float32"),"invalid dtype")
    ensure("continuous" in kinds, "no numeric output")
    return plan


def continuous(layout, atol, rtol, dtype="float32"):
    return dict(kind="continuous",dtype=dtype,layout=layout,atol=atol,rtol=rtol,max_errors=0)


def discrete(layout, dtype="int64"):
    return dict(kind="discrete",dtype=dtype,layout=layout,max_errors=0)


def archive(path):
    import numpy as np
    with np.load(path, allow_pickle=False) as z:
        ensure(len(z.files)==len(set(z.files)), "duplicate NPZ members")
        return {k:z[k] for k in z.files}


def validate_output(values, rules):
    import numpy as np
    ensure(type(values) is dict, "model must return a dict")
    ensure(set(values)==set(rules), "EXPORT_FIELDS_CHANGED: missing=%s extra=%s" %
           (sorted(set(rules)-set(values)),sorted(set(values)-set(rules))))
    for k,r in rules.items():
        v=values[k]
        ensure(isinstance(v,np.ndarray) and v.size>0, f"EMPTY_OR_INVALID:{k}")
        ensure(str(v.dtype)==r["dtype"], f"DTYPE_MISMATCH:{k}:{v.dtype}")
        ensure(v.ndim == len(r["layout"].split(",")), f"LAYOUT_RANK:{k}")
        ensure(bool(np.isfinite(v).all()), f"NONFINITE:{k}")
        ensure(v.size>r["max_errors"], f"VACUOUS_COUNT_LIMIT:{k}")


def scope(plan, names):
    from q41.driving_run_metadata import plan_run_scope
    groups = {axis:dict(checks=[]) for axis in ("functional","numeric")}
    for name, rule in plan["outputs"].items():
        group = "numeric" if rule["kind"]=="continuous" else "functional"
        groups[group]["checks"].append(dict(comparison=dict(array=name,layout=rule["layout"],sample_ids=names)))
    return plan_run_scope(groups, names, constrained=True)
