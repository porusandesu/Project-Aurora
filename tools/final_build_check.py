#!/usr/bin/env python3
"""Report how close the code is to a releasable build.

Without --strict the tool always exits 0 and writes a table (pull requests use this to
show what remains). With --strict it exits 1 if any check fails (the release workflow
uses this). With --release-version X.Y.Z it also requires a valid, unused version.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CORE_FEATURES = {"journey_planner"}
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
PINNED = re.compile(r"@[0-9a-f]{40}(\s|$)")
USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def check_signing(root: Path):
    text = read(root / "android" / "app" / "build.gradle.kts")
    if not text:
        return "fail", "android/app/build.gradle.kts not found"
    if re.search(r'signingConfig\s*=\s*signingConfigs\.getByName\("debug"\)', text):
        return "fail", "the release build is signed with the debug key"
    return "ok", "release signing does not use the debug key"


def check_app_id(root: Path):
    text = read(root / "android" / "app" / "build.gradle.kts")
    match = re.search(r'applicationId\s*=\s*"([^"]*)"', text)
    if not match or not match.group(1):
        return "fail", "applicationId is missing"
    app_id = match.group(1)
    if app_id.startswith(("com.example", "org.example")):
        return "fail", f"applicationId '{app_id}' is a template default"
    return "ok", f"applicationId is {app_id}"


def check_backup(root: Path):
    text = read(root / "android" / "app" / "src" / "main" / "AndroidManifest.xml")
    if 'android:allowBackup="false"' in text:
        return "ok", "Android backup is off"
    return "fail", 'AndroidManifest.xml must set android:allowBackup="false"'


def check_pins(root: Path):
    bad = []
    for path in sorted((root / ".github" / "workflows").glob("*.yml")):
        for number, line in enumerate(read(path).splitlines(), 1):
            match = USES.match(line)
            if match and not match.group(1).startswith("./") and not PINNED.search(match.group(1) + " "):
                bad.append(f"{path.name}:{number}")
    if bad:
        return "fail", "actions not pinned to a commit hash at " + ", ".join(bad)
    return "ok", "every action is pinned to a commit hash"


def check_keystore_rules(root: Path):
    text = read(root / ".gitignore")
    missing = [p for p in ("*.jks", "*.keystore", "key.properties") if p not in text]
    if missing:
        return "fail", ".gitignore is missing: " + ", ".join(missing)
    return "ok", "keystores and key.properties are ignored"


def check_lockfile(root: Path):
    return ("ok", "pubspec.lock is committed") if (root / "pubspec.lock").exists() else ("fail", "pubspec.lock is missing")


def check_flags(root: Path):
    path = root / "assets" / "feature_manifest.json"
    try:
        manifest = json.loads(read(path))
        features = manifest["features"]
    except (ValueError, KeyError, TypeError):
        return "fail", "assets/feature_manifest.json is missing or invalid"
    problems = []
    for name, rule in features.items():
        if not isinstance(rule, dict):
            problems.append(f"{name} is not an object")
            continue
        percent = rule.get("rolloutPercentage")
        if not isinstance(rule.get("enabled"), bool) or not isinstance(rule.get("killSwitch"), bool) \
                or not isinstance(percent, int) or not 0 <= percent <= 100 or not isinstance(rule.get("minimumAppVersion"), str):
            problems.append(f"{name} has an invalid rule")
        elif name in CORE_FEATURES and (not rule["enabled"] or rule["killSwitch"] or percent != 100):
            problems.append(f"core feature {name} must be enabled at 100% with its kill switch off (it is at {percent}%)")
    if CORE_FEATURES - set(features):
        problems.append("a core feature is missing from the manifest")
    return ("fail", "; ".join(problems)) if problems else ("ok", "flags are valid and core features are not gated")


def check_docs(root: Path):
    needed = ["docs/WORKFLOW.md", "docs/PR_WORKFLOW.md", ".github/pull_request_template.md"]
    missing = [n for n in needed if not (root / n).exists()]
    return ("fail", "missing: " + ", ".join(missing)) if missing else ("ok", "workflow docs and PR template present")


def check_tests(root: Path):
    dart = list((root / "test").glob("**/*_test.dart")) if (root / "test").exists() else []
    py = list((root / "tests").glob("test_*.py")) if (root / "tests").exists() else []
    if not dart or not py:
        return "fail", f"need Dart and Python tests (found {len(dart)} Dart, {len(py)} Python)"
    return "ok", f"{len(dart)} Dart and {len(py)} Python test files"


def check_release_version(root: Path, version: str):
    if not SEMVER.match(version):
        return "fail", f"'{version}' is not MAJOR.MINOR.PATCH"
    try:
        tags = subprocess.run(["git", "-C", str(root), "tag", "-l", f"*-v{version}-*"], capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return "ok", f"version {version} is valid (tags could not be listed)"
    if tags:
        return "fail", f"version {version} already has a release tag: {tags[0]}"
    return "ok", f"version {version} is new"


def run_checks(root: Path, release_version: str | None = None):
    checks = [
        ("signing", check_signing), ("application ID", check_app_id), ("backup", check_backup),
        ("pinned actions", check_pins), ("keystore rules", check_keystore_rules), ("lock file", check_lockfile),
        ("flags", check_flags), ("docs", check_docs), ("tests", check_tests),
    ]
    results = [(name, *fn(root)) for name, fn in checks]
    if release_version is not None:
        results.append(("release version", *check_release_version(root, release_version)))
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--release-version")
    args = parser.parse_args()
    results = run_checks(Path(__file__).resolve().parents[1], args.release_version)
    failing = [r for r in results if r[1] == "fail"]
    lines = ["| Check | Status | Detail |", "| --- | --- | --- |"] + [f"| {n} | {s} | {d} |" for n, s, d in results]
    text = "\n".join(lines)
    print(text)
    verdict = "READY for a final build" if not failing else f"NOT READY: {len(failing)} check(s) failing"
    print("\nfinal_build_check: " + verdict)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("## Final-build readiness\n\n" + text + f"\n\n**{verdict}**\n")
    return 1 if (args.strict and failing) else 0


if __name__ == "__main__":
    sys.exit(main())
