#!/usr/bin/env python3
"""Check a pull request's branch, title and description against the workflow rules.

Reads the pull request event file named by GITHUB_EVENT_PATH (or the first argument).
Nothing from the description is run or interpolated into a shell. On a draft pull
request, errors are reported as warnings.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

BRANCH = re.compile(r"^(codex|fix|chore)/[a-z0-9._-]+$")
TITLE = re.compile(r"^B\d{1,2}[a-z]?: \S")
HEADINGS = ["What and why", "Scope", "Privacy and safety", "Evidence", "Rollout"]
CHECKED_SECTIONS = ["Privacy and safety", "Evidence"]
MAX_CHANGED_LINES = 800


def sections(body: str) -> dict[str, str]:
    found: dict[str, list[str]] = {}
    current = None
    for line in body.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            current = match.group(1)
            found[current] = []
        elif current is not None:
            found[current].append(line)
    return {name: "\n".join(lines) for name, lines in found.items()}


def check(event: dict) -> tuple[list[str], list[str]]:
    pr = event.get("pull_request")
    if not pr:
        return [], []
    errors, warnings = [], []
    branch = (pr.get("head") or {}).get("ref", "")
    title = pr.get("title") or ""
    body = pr.get("body") or ""
    if not BRANCH.match(branch):
        errors.append("Branch name must be codex/<task>, fix/<task> or chore/<task> (lowercase letters, digits, dots, dashes, underscores).")
    if not TITLE.match(title):
        errors.append("Title must start with the brief ID and a colon, for example 'B01: Keep settings separate'.")
    parts = sections(body)
    for heading in HEADINGS:
        if heading not in parts:
            errors.append(f"The description is missing the '{heading}' section from the pull request template.")
    if not re.search(r"Task reference:[ \t]*\S", body):
        errors.append("The description needs a 'Task reference:' with the brief ID.")
    for heading in CHECKED_SECTIONS:
        for line in parts.get(heading, "").splitlines():
            if re.match(r"^\s*[-*]\s*\[ \]", line) and not re.search(r"n/?a", line, re.IGNORECASE):
                errors.append(f"Untick or explain with N/A in '{heading}': {line.strip()[:80]}")
    changed = int(pr.get("additions") or 0) + int(pr.get("deletions") or 0)
    if changed > MAX_CHANGED_LINES:
        warnings.append(f"{changed} changed lines. Split the work into smaller slices (over {MAX_CHANGED_LINES}).")
    if pr.get("draft"):
        warnings = [f"(draft) {e}" for e in errors] + warnings
        errors = []
    return errors, warnings


def main(argv: list[str]) -> int:
    path = argv[1] if len(argv) > 1 else os.environ.get("GITHUB_EVENT_PATH", "")
    if not path or not Path(path).exists():
        print("pr_hygiene: no event file, skipped")
        return 0
    event = json.loads(Path(path).read_text(encoding="utf-8"))
    errors, warnings = check(event)
    if "pull_request" not in event:
        print("pr_hygiene: not a pull request, skipped")
        return 0
    lines = [f"- ERROR: {e}" for e in errors] + [f"- warning: {w}" for w in warnings]
    print("\n".join(lines) if lines else "pr_hygiene: all checks passed")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("## pr-hygiene\n\n" + ("\n".join(lines) if lines else "All checks passed.") + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
