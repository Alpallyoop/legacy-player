"""Summarise the problem reports collected by server/report_receiver.py, most common first.

    python tools/read_reports.py reports            # the problems, grouped
    python tools/read_reports.py reports <fingerprint>   # the newest report for one problem, in full
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

# Reports come from anyone on the internet. Their text is printed to the reader's terminal, where an escape sequence
# (ESC [ ..., OSC 52 ...) could rewrite the screen, change the window title or fill the clipboard. Control characters
# are shown as "?" instead. (Audit 2026-12-05.)
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")


def plain(value) -> str:
    return _CONTROL.sub("?", str(value))


def main() -> int:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "reports")
    index = folder / "index.jsonl"
    if not index.exists():
        print("No reports yet.")
        return 0
    rows = [json.loads(line) for line in index.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(sys.argv) > 2:
        wanted = sys.argv[2]
        files = sorted(folder.glob(f"*/{wanted}/*.json"), key=lambda p: p.stat().st_mtime)
        if not files:
            print("No report with that fingerprint.")
            return 1
        print(files[-1].read_text(encoding="utf-8"))
        return 0
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["fingerprint"]].append(r)
    print(f"{len(rows)} reports, {len(groups)} different problems\n")
    for fp, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        versions = sorted({plain(i.get("version")) for i in items})
        last = items[-1]
        print(f"{len(items):>4}x  {plain(fp)}  {plain(last.get('kind'))}  {plain(last.get('error'))}: {plain(last.get('message'))}")
        print(f"        versions {', '.join(versions)}; last seen {plain(last.get('day'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
