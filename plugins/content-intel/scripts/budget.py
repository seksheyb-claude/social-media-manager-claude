#!/usr/bin/env python3
"""Track the monthly Composio call budget.

Reads <vault>/_analytics/composio-calls.jsonl (one JSON object per line:
{ts, skill, calls}). Month = the calendar month of CI_NOW/cilib.now_iso().

  budget.py --vault V [--reserve N] [--cap N] [--log-call SKILL N]

Prints {month, mtd_calls, cap, remaining, ok} plus a `reason` string when
`ok` is false. `cap` defaults to ./content-intel.config.yaml
`budget.composio_monthly_cap`, else 20000. --log-call appends a row (applied
before the month is tallied, so it counts toward mtd_calls in the same
invocation). --reserve N makes `ok` false (and exits 1) when
mtd_calls + N > 0.9 * cap; without --reserve exit is always 0."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

LOG_NAME = "composio-calls.jsonl"


def load_rows(path):
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def mtd_calls(rows, month):
    return sum(int(r.get("calls") or 0) for r in rows if str(r.get("ts") or "")[:7] == month)


def resolve_cap(cap_arg):
    if cap_arg is not None:
        return int(cap_arg)
    try:
        cfg = cilib.load_config()
    except SystemExit:
        return 20000
    cap = (cfg.get("budget") or {}).get("composio_monthly_cap")
    return int(cap) if cap else 20000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--reserve", type=int)
    ap.add_argument("--cap", type=int)
    ap.add_argument("--log-call", nargs=2, metavar=("SKILL", "N"))
    a = ap.parse_args()
    vault = cilib.vault_from_args(a)
    log_path = Path(vault) / cilib.ANALYTICS_DIR / LOG_NAME

    if a.log_call:
        skill, n = a.log_call
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": cilib.now_iso(), "skill": skill, "calls": int(n)}) + "\n")

    cap = resolve_cap(a.cap)
    month = cilib.now_iso()[:7]
    rows = load_rows(log_path)
    mtd = mtd_calls(rows, month)
    remaining = cap - mtd

    ok = True
    exit_code = 0
    reason = None
    if a.reserve is not None:
        if mtd + a.reserve > 0.9 * cap:
            ok = False
            exit_code = 1
            reason = (f"budget: {mtd} calls used + {a.reserve} reserved would exceed "
                      f"90% of the {cap}-call monthly cap ({remaining} remaining)")

    out = {"month": month, "mtd_calls": mtd, "cap": cap, "remaining": remaining, "ok": ok}
    if reason is not None:
        out["reason"] = reason
    cilib.jprint(out)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
