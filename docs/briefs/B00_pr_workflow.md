# B00: Pull request workflow and final-build gate

Do this before any further task.

Status note: the first slices (settings, dataset updates, schema, journeys, Plus Codes, shared-place messages, directions) were built before this gate existed, so they were not checked by it. Build the gate now, then run it over the existing code and fix whatever it reports before starting the next slice.

```
Task: Make every pull request pass one required check (pr-gate), and report how close the code is to a releasable build.
Task reference: B00
Allowed to change: .github/, tools/, tests/, docs/, .gitignore, AGENTS.md
Must not: change app behaviour (lib/, android/, ios/, assets/); add dependencies; add third-party actions
          beyond the ones already used, and pin every action to a full commit hash; print secrets or private terms in logs
Plan first: show the plan and wait for approval
```

## Why next

Every later task is checked by this workflow. Without it, mistakes reach `main` and are found late. It also keeps a running answer to the question "what stands between this code and a final build?".

## Deliverables

1. `.github/workflows/ci.yml` gains three jobs next to the existing `privacy`, `verify` and `ios-simulator` jobs:
   - `pr-hygiene` (pull requests only) runs `python3 tools/pr_hygiene.py`.
   - `final-build-readiness` runs `python3 tools/final_build_check.py` (report only).
   - `pr-gate` runs always, needs `privacy`, `verify`, `pr-hygiene` and `final-build-readiness` (not `ios-simulator`, which is advisory while Android is the only launch target), and runs `python3 tools/gate_results.py` with the needs results passed in an environment variable. It passes only if every needed job succeeded; a skipped `pr-hygiene` is allowed on pushes to `main`.
2. `tools/pr_hygiene.py` reads the pull request event file and reports problems:
   - branch name matches `codex/`, `fix/` or `chore/` followed by lowercase letters, digits, dots, dashes or underscores;
   - title starts with a brief ID such as `B00`, `B01` or `B2b`, followed by a colon;
   - body contains the five template headings (What and why, Scope, Privacy and safety, Evidence, Rollout);
   - a non-empty `Task reference:` line;
   - every checkbox in Privacy and safety and in Evidence is ticked;
   - more than 800 changed lines is a warning;
   - on a draft pull request, errors are reported as warnings.
3. `tools/final_build_check.py` checks and reports (see the list below). Without `--strict` it exits 0 and writes a table to the job summary. With `--strict` it exits 1 if any check fails. With `--release-version X.Y.Z` it also requires a valid new version.
4. `tools/gate_results.py` implements the gate rule above and prints a short table.
5. `android-release.yml` replaces its debug-signing guard with `python3 tools/final_build_check.py --strict --release-version "$RELEASE_VERSION"`, run after the release manifest is written and before the build.
6. `.gitignore` ignores keystores and signing property files (`*.jks`, `*.keystore`, `key.properties`).
7. Tests for all three scripts in `tests/`.

## Final-build readiness checks

| Check | Fails when |
| --- | --- |
| signing | the release build uses the debug signing config |
| application ID | it is empty or starts with `com.example` or `org.example` |
| backup | the Android manifest does not set `android:allowBackup="false"` |
| pinned actions | any `uses:` in a workflow is not pinned to a 40-character commit hash (local `./` actions excepted) |
| keystore rules | `.gitignore` lacks rules for keystores and `key.properties` |
| lock file | `pubspec.lock` is missing |
| flags | `assets/feature_manifest.json` is invalid, or a core feature (`journey_planner`) is not enabled at 100% with its kill switch off |
| docs | `docs/WORKFLOW.md`, `docs/PR_WORKFLOW.md` or the pull request template is missing |
| tests | there are no Dart tests or no Python tests |
| release version | (with `--release-version`) the version is not `MAJOR.MINOR.PATCH`, or a tag already exists for it |

A core feature is never gated by a rollout percentage for passengers. Staged rollout of builds uses the store, and features that can fail use the signed flags manifest.

## Acceptance tests

- Each script has unit tests for passing and failing inputs, including a draft pull request, a missing heading, an unticked box, a bad branch name, a bad title and an oversize change.
- `final_build_check.py` reports every failing check by name and never prints secrets.
- `gate_results.py` passes on success and skipped, and fails on failure, cancelled and missing results.
- A draft pull request opened from a `codex/` branch shows `pr-gate`; it is green when everything passes.
- A pull request with a missing task reference or an unticked privacy box shows a failing `pr-hygiene` (a warning while still a draft).
- A manual release attempt on the current code is refused by the strict readiness check until signing is configured.

## Done when

`python3 -m unittest discover -s tests`, `dart format`, `flutter analyze`, `flutter test` and `python3 tools/privacy_check.py` pass; the pull request is green on `pr-gate`; the owner has made `pr-gate` a required check. A reference implementation may already exist as a patch from the owner. If so, check it against this brief, fix gaps and add missing tests instead of rewriting it.
