"""Gate dispatch using fresh Codex 300-minute quota observations."""
import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path


def reset_time(value):
    if value.isdigit():
        return datetime.fromtimestamp(int(value), timezone.utc)
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.tzinfo is None:
        raise ValueError("Missing time zone")
    return date.astimezone(timezone.utc)


def decide(old, action, now, used=None, reset=None):
    state = dict(old, resetsAt=old.get("resetsAt"), active=False, checked=now.isoformat(), decision="PAUSE")
    if action == "stop":
        return dict(state, decision="STOP")
    if old and "resetsAt" not in old:
        raise ValueError("Archive legacy batch.json after stopping v1.1")
    previous = reset_time(old["resetsAt"]) if old.get("resetsAt") else None
    try:
        end = reset_time(reset or "")
        percent = Decimal(used or "")
        if not percent.is_finite() or not 0 <= percent <= 100:
            return state
    except (InvalidOperation, ValueError, OSError, OverflowError):
        return state
    if end <= now or (previous and end < previous):
        return state
    if action == "check":
        if not old.get("active") or end != previous:
            return dict(state, decision="RECHECK")
    elif previous and (now < previous or end <= previous):
        return dict(state, decision="WAIT")
    if action == "start":
        state["start"] = now.isoformat()
    ok = percent <= 97
    return dict(state, resetsAt=end.isoformat(), usedPercent=str(percent),
                decision="CONTINUE" if ok else "LOW", active=ok)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "check", "stop", "status"])
    parser.add_argument("used", nargs="?")
    parser.add_argument("reset", nargs="?")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent / "runs"
    root.mkdir(exist_ok=True)
    path = root / "batch.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    if args.action == "status":
        print(old)
        return
    if args.action == "start" and old.get("active"):
        raise SystemExit("Active batch: check before restarting")
    state = decide(old, args.action, datetime.now(timezone.utc), args.used, args.reset)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(path)
    with (root / "batches.jsonl").open("a") as log:
        print(json.dumps(state), file=log)
    print(state)
    if state["decision"] not in ("CONTINUE", "STOP"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
