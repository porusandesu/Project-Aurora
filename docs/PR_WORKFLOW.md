# Pull request workflow

Every change reaches `main` through a pull request that passes one required check, `pr-gate`. The goal is that a build on `main` is always one step from a releasable build.

## What runs on every pull request

| Job | What it checks |
| --- | --- |
| `privacy` | Dependencies, network code, permissions, backup setting, local paths and private terms (see `tools/privacy_check.py`) |
| `verify` | Formatting, analysis, Python tests, Dart tests, an Android debug build and an offline emulator smoke test |
| `ios-simulator` | The iOS simulator build. Advisory: it is not part of `pr-gate` while Android is the only launch target, so a GitHub macOS runner outage does not block merging. Re-run it if it fails to start |
| `pr-hygiene` | Branch name, title with a brief ID, completed template, task reference and size |
| `final-build-readiness` | Release-readiness report: signing, application ID, backup, pinned actions, keystore rules, lock file, flags, docs and tests |
| `pr-gate` | The only required check. It passes only when `privacy`, `verify`, `pr-hygiene` and `final-build-readiness` passed |

`final-build-readiness` only reports on a pull request. It fails the release workflow, which runs it in strict mode. Its summary tells you what still stands between the current code and a releasable build.

## Rules for pull requests

- Branch name: `codex/<task>` (or `fix/<task>`, `chore/<task>`).
- Title starts with the brief ID, for example `B01: Keep settings separate from the dataset`.
- Use the pull request template. Every box in Privacy and safety and Evidence is ticked, or the line explains why not.
- Open it as a draft until `pr-gate` is green.
- One slice per pull request. Over 800 changed lines produces a warning to split it.

## Repository settings (owner, once)

- Require a pull request and the `pr-gate` check before merging to `main`.
- Block force pushes. Require linear history.
- Add the `PRIVATE_TERMS` secret (a regular expression with word boundaries).
- Release signing secrets are added before the first release (see `docs/WORKFLOW.md`).

## Release workflow

The release workflow runs `tools/final_build_check.py --strict` after the release manifest is written and before the build. A release is refused while any readiness check fails. A release version must be new (no existing tag for it).
