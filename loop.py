"""Local runner. Only execute trusted task scripts."""
import argparse
import hashlib
import json
import os
import platform
import runpy
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["approve", "run", "review", "status"])
parser.add_argument("version")
args = parser.parse_args()
import re
v = args.version
if not re.fullmatch(r"[0-9]{3,}-v[1-9][0-9]*", v) or not __debug__:
    sys.exit("Use e.g. 001-v1 and enable assertions")
root = Path("runs")
root.mkdir(exist_ok=True)
lock = (root / "lock").open("a+b")
try:
    if os.name == "nt":
        import msvcrt
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit("Busy or lock unavailable")
folder = root / v
folder.mkdir(exist_ok=True)
base = Path("tasks") / v
plan = base.with_suffix(".md")
script = base.with_suffix(".py")
check = base.with_suffix(".check.py")
approval = folder / "approval.json"
checkpoint = folder / "state.json"
result = folder / "result.json"
report = folder / "review.json"

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")
    tmp.replace(path)

def hashes(paths):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def log(message):
    with (folder / "events.log").open("a", encoding="utf8") as out:
        print(datetime.now(timezone.utc).isoformat(), args.action, v, message, file=out)

def main():
    if args.action == "status":
        print("Saved records only")
        for p in (approval, checkpoint, result, report):
            print(p.name, read(p) if p.exists() else "-")
        return
    paths = [plan, Path("loop.py")]
    for line in plan.read_text(encoding="utf8").splitlines():
        if line.startswith("INPUT "):
            p = Path(line[6:].strip())
            require(p.resolve().is_relative_to(Path("inputs").resolve()), "Invalid input")
            paths.append(p)
    require(len(paths) > 2, "Missing INPUT lines")
    manifest = hashes(paths)
    if args.action == "approve" and not approval.exists():
        write(approval, manifest)
    require(read(approval) == manifest, "Plan or inputs changed. Create new version")
    if args.action == "approve":
        print("APPROVED", v)
        return
    paths.append(script)
    signature = hashes(paths)
    state = read(checkpoint) if checkpoint.exists() else {"files": signature, "data": {}}
    require(state["files"] == signature, "Task changed. Create new version")
    if args.action == "run" and "output" not in state:
        def save():
            require(hashes(paths) == signature, "Files changed during execution")
            write(checkpoint, state)
        save()
        data = state["data"]
        output = runpy.run_path(str(script))["run"](save, data)
        require(output is not None, "Missing result")
        state["output"] = output
        save()
    require("output" in state, "Run incomplete")
    if args.action == "run" and not result.exists():
        write(result, state["output"])
    require(read(result) == state["output"], "Result changed")
    if args.action == "run":
        print("READY FOR REVIEW", read(result))
        return
    evidence = hashes(paths + [check, result, checkpoint])
    if not report.exists():
        review = runpy.run_path(str(check))["review"](read(result))
        require(type(review.get("passed")) is bool and review.get("reason"), "Invalid review")
        require(hashes(paths + [check, result, checkpoint]) == evidence, "Evidence changed")
        write(report, {"files": evidence, "review": review})
    saved = read(report)
    require(saved["files"] == evidence, "Review evidence changed")
    print(saved["review"])
    require(saved["review"]["passed"], "Review failed. Preserve evidence and revise")

log([sys.version, platform.system(), platform.machine(), sys.argv[1:]])
try:
    main()
except BaseException:
    log(traceback.format_exc())
    raise
log("OK")
