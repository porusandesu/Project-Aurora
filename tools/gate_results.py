#!/usr/bin/env python3
"""Decide the single required pull request check from the results of the other jobs.

Reads the JSON in the RESULTS environment variable (the workflow passes toJSON(needs)).
A job passes when its result is success. A skipped job is allowed only if it is listed
in ALLOW_SKIPPED (pr-hygiene is skipped on pushes to main).
"""

from __future__ import annotations

import json
import os
import sys

ALLOW_SKIPPED = {"pr-hygiene"}


def decide(needs: dict) -> tuple[list[tuple[str, str, bool]], list[str]]:
    rows, failed = [], []
    for name in sorted(needs):
        result = (needs[name] or {}).get("result", "missing")
        good = result == "success" or (result == "skipped" and name in ALLOW_SKIPPED)
        rows.append((name, result, good))
        if not good:
            failed.append(name)
    if not needs:
        failed.append("(no results received)")
    return rows, failed


def main() -> int:
    try:
        needs = json.loads(os.environ.get("RESULTS", "{}"))
    except json.JSONDecodeError:
        print("pr-gate: RESULTS is not valid JSON")
        return 1
    rows, failed = decide(needs)
    lines = ["| Job | Result |", "| --- | --- |"] + [f"| {n} | {r}{'' if ok else ' (blocking)'} |" for n, r, ok in rows]
    text = "\n".join(lines)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("## pr-gate\n\n" + text + "\n")
    if failed:
        print("pr-gate: blocked by " + ", ".join(failed))
        return 1
    print("pr-gate: every check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
