import copy
import unittest
from unittest.mock import patch

from tools import dependabot_versions_doctor as doctor


class VersionsDoctorTest(unittest.TestCase):
    def setUp(self):
        self.baseline = {
            "version": "1.9.5",
            "dependencies": {"@clack/prompts": "1.9.0"},
            "devDependencies": {"@types/node": "24.19.4"},
            "scripts": {"test": "node --test"},
        }

    def test_selects_one_upgrade(self):
        candidate = copy.deepcopy(self.baseline)
        candidate["devDependencies"]["@types/node"] = "24.19.5"
        self.assertEqual(doctor.changed_packages(self.baseline, candidate),
                         ("@types/node", "24.19.4", "24.19.5"))

    def test_rejects_non_version_changes_and_multiple_upgrades(self):
        for mutation in (
            {"scripts": {"test": "changed"}},
            {"dependencies": {"@clack/prompts": "1.8.0"}},
            {"dependencies": {"@clack/prompts": "^1.9.1"}},
            {"dependencies": {"@clack/prompts": "1.9.1"}, "devDependencies": {"@types/node": "24.19.5"}},
        ):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                doctor.changed_packages(self.baseline, self.baseline | mutation)

    def test_ignores_a_fork_and_an_impersonating_account(self):
        repo = "owner/repo"
        pr = {
            "user": {"login": "dependabot[bot]", "id": 49699333},
            "base": {"ref": "main"},
            "head": {"repo": {"full_name": repo}, "ref": "dependabot/npm_and_yarn/pkg-1.0.1"},
        }
        self.assertTrue(doctor.is_dependabot(pr, repo))
        fork = copy.deepcopy(pr)
        fork["head"]["repo"]["full_name"] = "outsider/repo"
        self.assertFalse(doctor.is_dependabot(fork, repo))
        pr["user"]["id"] = 1
        self.assertFalse(doctor.is_dependabot(pr, repo))

    def test_selects_one_transitive_lockfile_pin(self):
        baseline = {"packages": {"": self.baseline, "node_modules/transitive": {"version": "1.2.3"}}}
        candidate = copy.deepcopy(baseline)
        candidate["packages"]["node_modules/transitive"]["version"] = "1.2.4"
        self.assertEqual(doctor.changed_transitive_pin(baseline, candidate),
                         ("transitive", "1.2.3", "1.2.4"))
        candidate["packages"][""]["version"] = "1.9.6"
        with self.assertRaises(ValueError):
            doctor.changed_transitive_pin(baseline, candidate)

    def test_only_exact_pr_head_with_successful_doctor_job_passes(self):
        repo, branch, head, base = "owner/repo", "dependabot/npm_and_yarn/pkg", "a" * 40, "b" * 40
        exact = {"head_sha": head, "head_repository": {"full_name": repo},
                 "head_branch": branch, "status": "completed", "conclusion": "success", "id": 9}
        for changed in (
            {"head_sha": "b" * 40},
            {"head_branch": "other"},
            {"conclusion": "failure"},
            {"status": "in_progress"},
        ):
            with self.subTest(changed=changed), patch.object(
                doctor, "github", return_value={"workflow_runs": [exact | changed]}
            ):
                self.assertFalse(doctor.doctor_passed(repo, 45, branch, head, base))
        for job_result, log_base, expected in (
            ("skipped", base, False), ("success", head, False), ("success", base, True),
        ):
            with self.subTest(job_result=job_result, log_base=log_base), patch.object(doctor, "github", side_effect=[
                {"workflow_runs": [exact]},
                {"jobs": [{"name": "Versions-Doctor", "conclusion": job_result, "id": 22}]},
            ]), patch.object(doctor, "command", return_value=f"timestamp Versions-Doctor verified PR 45 head {head} base {log_base}"):
                self.assertEqual(doctor.doctor_passed(repo, 45, branch, head, base), expected)
