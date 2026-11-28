import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import final_build_check as fb  # noqa: E402
import gate_results as gr  # noqa: E402
import pr_hygiene as ph  # noqa: E402

GOOD_BODY = """## What and why

Adds a thing. Task reference: B01

## Scope

- [x] One slice

## Privacy and safety

- [x] No new dependency
- [ ] Nothing to ship here. N/A: documentation only

## Evidence

- [x] Tests added

## Rollout

- [x] Behind a flag
"""


def event(title="B01: Do a thing", branch="codex/do-a-thing", body=GOOD_BODY, draft=False, changed=(10, 5)):
    return {"pull_request": {"title": title, "body": body, "draft": draft, "head": {"ref": branch},
                             "additions": changed[0], "deletions": changed[1]}}


class PrHygieneTests(unittest.TestCase):
    def test_good_pull_request_passes(self):
        self.assertEqual(ph.check(event()), ([], []))

    def test_bad_branch_and_title_fail(self):
        errors, _ = ph.check(event(title="Do a thing", branch="my-branch"))
        self.assertEqual(len(errors), 2)

    def test_brief_id_with_letter_is_accepted(self):
        self.assertEqual(ph.check(event(title="B2b: Schema version 2"))[0], [])

    def test_missing_heading_fails(self):
        errors, _ = ph.check(event(body=GOOD_BODY.replace("## Rollout", "## Other")))
        self.assertTrue(any("Rollout" in e for e in errors))

    def test_unticked_box_fails_unless_not_applicable(self):
        errors, _ = ph.check(event(body=GOOD_BODY.replace("- [x] No new dependency", "- [ ] No new dependency")))
        self.assertEqual(len(errors), 1)

    def test_missing_task_reference_fails(self):
        errors, _ = ph.check(event(body=GOOD_BODY.replace("Task reference: B01", "Task reference:")))
        self.assertTrue(any("Task reference" in e for e in errors))

    def test_oversize_change_warns(self):
        errors, warnings = ph.check(event(changed=(700, 200)))
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)

    def test_draft_turns_errors_into_warnings(self):
        errors, warnings = ph.check(event(title="bad", draft=True))
        self.assertEqual(errors, [])
        self.assertTrue(warnings and warnings[0].startswith("(draft)"))

    def test_non_pull_request_is_skipped(self):
        self.assertEqual(ph.check({"ref": "main"}), ([], []))


class GateTests(unittest.TestCase):
    def test_all_success_passes(self):
        _, failed = gr.decide({"a": {"result": "success"}, "b": {"result": "success"}})
        self.assertEqual(failed, [])

    def test_failure_cancelled_and_missing_block(self):
        for result in ("failure", "cancelled", "missing"):
            _, failed = gr.decide({"a": {"result": result}})
            self.assertEqual(failed, ["a"])

    def test_skipped_allowed_only_for_pr_hygiene(self):
        _, failed = gr.decide({"pr-hygiene": {"result": "skipped"}, "verify": {"result": "skipped"}})
        self.assertEqual(failed, ["verify"])

    def test_empty_results_block(self):
        _, failed = gr.decide({})
        self.assertTrue(failed)


def make_project(root: Path, **override):
    files = {
        "android/app/build.gradle.kts": 'android { defaultConfig { applicationId = "org.demo.app" }\nbuildTypes { release { signingConfig = signingConfigs.getByName("release") } } }\n',
        "android/app/src/main/AndroidManifest.xml": '<manifest><application android:allowBackup="false"/></manifest>',
        ".github/workflows/ci.yml": "jobs:\n  a:\n    steps:\n      - uses: actions/checkout@" + "a" * 40 + " # v4\n",
        ".gitignore": "*.jks\n*.keystore\nkey.properties\n",
        "pubspec.lock": "packages: {}\n",
        "assets/feature_manifest.json": json.dumps({"features": {"journey_planner": {"enabled": True, "rolloutPercentage": 100, "minimumAppVersion": "1.0.0", "killSwitch": False}}}),
        "docs/WORKFLOW.md": "x", "docs/PR_WORKFLOW.md": "x", ".github/pull_request_template.md": "x",
        "test/a_test.dart": "x", "tests/test_a.py": "x",
    }
    files.update(override)
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class FinalBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def status(self, name, **kw):
        return {n: (s, d) for n, s, d in fb.run_checks(self.root, **kw)}[name]

    def test_good_project_is_ready(self):
        make_project(self.root)
        self.assertEqual([r for r in fb.run_checks(self.root) if r[1] == "fail"], [])

    def test_debug_signing_fails(self):
        make_project(self.root, **{"android/app/build.gradle.kts": 'applicationId = "org.demo.app"\nsigningConfig = signingConfigs.getByName("debug")\n'})
        self.assertEqual(self.status("signing")[0], "fail")

    def test_template_application_id_fails(self):
        make_project(self.root, **{"android/app/build.gradle.kts": 'applicationId = "com.example.app"\n'})
        self.assertEqual(self.status("application ID")[0], "fail")

    def test_backup_must_be_off(self):
        make_project(self.root, **{"android/app/src/main/AndroidManifest.xml": "<manifest><application/></manifest>"})
        self.assertEqual(self.status("backup")[0], "fail")

    def test_unpinned_action_fails_and_local_action_is_fine(self):
        make_project(self.root, **{".github/workflows/ci.yml": "      - uses: actions/checkout@v4\n      - uses: ./local\n"})
        status, detail = self.status("pinned actions")
        self.assertEqual(status, "fail")
        self.assertIn("ci.yml:1", detail)
        self.assertNotIn("ci.yml:2", detail)

    def test_missing_keystore_rules_fail(self):
        make_project(self.root, **{".gitignore": "build/\n"})
        self.assertEqual(self.status("keystore rules")[0], "fail")

    def test_core_feature_gated_fails(self):
        gated = {"features": {"journey_planner": {"enabled": True, "rolloutPercentage": 10, "minimumAppVersion": "1.0.0", "killSwitch": False}}}
        make_project(self.root, **{"assets/feature_manifest.json": json.dumps(gated)})
        status, detail = self.status("flags")
        self.assertEqual(status, "fail")
        self.assertIn("10%", detail)

    def test_invalid_flags_fail(self):
        make_project(self.root, **{"assets/feature_manifest.json": "not json"})
        self.assertEqual(self.status("flags")[0], "fail")

    def test_missing_docs_and_tests_fail(self):
        make_project(self.root)
        (self.root / "docs" / "PR_WORKFLOW.md").unlink()
        (self.root / "tests" / "test_a.py").unlink()
        self.assertEqual(self.status("docs")[0], "fail")
        self.assertEqual(self.status("tests")[0], "fail")

    def test_release_version_must_be_semver(self):
        make_project(self.root)
        self.assertEqual(self.status("release version", release_version="1.2")[0], "fail")
        self.assertEqual(self.status("release version", release_version="1.2.3")[0], "ok")


if __name__ == "__main__":
    unittest.main()
