import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InstallerPackageContract(unittest.TestCase):
    def test_active_codex_only_bootstrap_was_removed(self):
        self.assertFalse((ROOT / "Installation.bootstrap.prompt.md").exists())

    def test_package_declares_only_the_direct_init_runtime_dependencies(self):
        package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        current_version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(package["name"], "@tomtastisch/agent-governance")
        self.assertEqual(package["version"], current_version)
        self.assertEqual(package["engines"]["node"], ">=24")
        self.assertEqual(set(package["dependencies"]), {"@clack/prompts", "@toon-format/toon", "smol-toml"})
        self.assertEqual(
            package["keywords"],
            [
                "agent-governance",
                "ai-governance",
                "governance-as-code",
                "policy-as-code",
                "ai-agents",
                "coding-agents",
                "claude-code",
                "codex",
                "opencode",
                "openclaw",
                "agents-md",
                "claude-md",
                "coding-agent-governance",
                "ai-security",
                "developer-tools",
                "cli",
                "harness-agnostic",
                "llm",
                "installer",
            ],
        )
        self.assertIn("interactive", package["description"].lower())
        self.assertRegex(package["devDependencies"]["@types/node"], r"^24\.\d+\.\d+$")
        self.assertEqual(package["bin"]["agent-governance"], "dist/cli.js")
        self.assertNotIn("integrations", package["files"])
        self.assertTrue(package["publishConfig"]["provenance"])
        self.assertEqual(package["scripts"]["test:package"], "tests/e2e/run_package_consumers.sh")
        self.assertEqual(package["scripts"]["license:check"], "node tools/verify-licenses.mjs")

    def test_lockfile_matches_direct_package_pins(self):
        package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        lock = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))["packages"]
        for section in ("dependencies", "devDependencies"):
            self.assertEqual(lock[""][section], package[section])
            for name, version in package[section].items():
                with self.subTest(section=section, name=name):
                    self.assertRegex(version, r"^\d+\.\d+\.\d+(?:-[\w.-]+)?$")
                    self.assertEqual(lock[f"node_modules/{name}"]["version"], version)

    def test_ci_runs_package_gates_on_linux_and_macos_without_real_home(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        for value in (
            "installer-package",
            "ubuntu-latest",
            "macos-latest",
            "npm ci --ignore-scripts",
            "npm run typecheck",
            "npm run build",
            "npm test",
            "npm audit --audit-level=high",
            "npm audit signatures --json --include-attestations",
            "npm run pack:check",
            "npm run test:package",
            "npm run license:check",
            'node: ["24", "26"]',
        ):
            self.assertIn(value, workflow)
        self.assertIn("tests/e2e/run_installer_fixture.sh", workflow)
        self.assertIn("tests/e2e/run_release_verifier_fixture.sh", workflow)
        self.assertNotIn("$HOME/.codex", workflow)

    def test_ci_installs_the_real_pty_driver_before_linux_installer_tests(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        installer_job = workflow.split("\n  installer-package:\n", 1)[1].split("\n  consistency-tests:\n", 1)[0]
        pty_setup = (
            "      - name: Install PTY test tool on Linux\n"
            "        if: runner.os == 'Linux'\n"
            "        run: |\n"
            "          sudo apt-get update\n"
            "          sudo apt-get install --yes expect\n"
        )

        self.assertIn(pty_setup, installer_job)
        self.assertLess(installer_job.index(pty_setup), installer_job.index("      - name: Install exact package toolchain\n"))

    def test_installer_fixture_runner_uses_only_temporary_home(self):
        runner = (ROOT / "tests" / "e2e" / "run_installer_fixture.sh").read_text(encoding="utf-8")
        self.assertIn("mktemp -d", runner)
        self.assertIn("--dry-run", runner)
        self.assertIn("dist/cli.js", runner)
        self.assertNotIn("$HOME/.codex", runner)

    def test_release_verifier_fixture_tolerates_benign_metadata_and_stays_fail_closed(self):
        runner = (ROOT / "tests" / "e2e" / "run_release_verifier_fixture.sh").read_text(encoding="utf-8")
        self.assertIn("mktemp -d", runner)
        self.assertIn("dist/cli.js", runner)
        self.assertIn(".DS_Store", runner)
        self.assertIn("stray.md", runner)
        self.assertIn("release_verifier_benign_metadata=PASS", runner)
        self.assertNotIn("$HOME/.codex", runner)

    def test_package_consumers_cover_tarball_npx_and_pnpm_dlx(self):
        runner = (ROOT / "tests" / "e2e" / "run_package_consumers.sh").read_text(encoding="utf-8")
        for value in ("npm pack", "npm install", "init --help", "init", "pnpm@10.15.0", "pnpm dlx"):
            self.assertIn(value, runner)
        self.assertIn("mktemp -d", runner)
        for value in (
            "init_status",
            '"outcome":"INVALID_INVOCATION"',
            "spawn_log",
            "test ! -s",
            "for manager in npm pnpm yarn bun",
        ):
            self.assertIn(value, runner)


if __name__ == "__main__":
    unittest.main()
