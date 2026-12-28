from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest

from codex_review import AI, LEAD, FINDING_FIELDS, register, snapshot, team_report
from codex_static import ReadScope, RunLimit

ROOT = Path(__file__).resolve().parents[1]
REVISION = "a" * 40
FILES = {"title.py": 'def title():\n    return "Synthetic review fixture"\n'}


class ReviewContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roles = register({p.name: p for p in (ROOT / "plugins").iterdir()})

    def test_six_existing_roles_and_authority(self):
        frozen = (ROOT / "scripts/ci/codex_roles.txt").read_text(encoding="utf-8").splitlines()
        actual = []
        for name, role in self.roles.items():
            actual.extend([
                f"plugin: {role['plugin']}", f"name: {name}", "tools: " + ", ".join(role["tools"]),
                "skills: " + ", ".join(skill.split(":")[1] for skill in role["skills"]),
            ])
        self.assertEqual(actual, frozen)
        for name in ("mobile-security-reviewer", AI, LEAD):
            with self.subTest(name=name):
                self.assertNotIn("Bash", self.roles[name]["tools"])
                reader = ReadScope(FILES, limit=2)
                request = {"callId": "safe", "tool": "fixture_read", "arguments": {"path": "title.py"}}
                self.assertTrue(reader.execute(request)["success"])
                self.assertFalse(reader.execute({**request, "tool": "shell_command"})["success"])
                with self.assertRaises(RunLimit):
                    reader.execute(request)

    def test_scoped_dispatch_deduplication_and_gaps(self):
        called = []

        def reviewer(name, role, revision, files):
            called.append((name, revision, files))
            self.assertTrue(role["skills"])
            finding = {field: "synthetic example" for field in FINDING_FIELDS}
            finding.update({"control": "Authorization", "path": "title.py", "line": 1})
            return {
                "status": "completed",
                "answer": json.dumps({"findings": [finding], "not_checked": ["runtime omitted"]}),
                "evidence": [{"path": "title.py", "status": "read"}],
            }

        scope = {"mobile": ["title.py"], "ai": ["title.py"], "source": ["title.py"]}
        report = team_report(self.roles, scope, REVISION, FILES, reviewer, ready=True)
        self.assertEqual(called, [("mobile-security-reviewer", REVISION, FILES), (AI, REVISION, FILES)])
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["findings"][0]["roles"], ["mobile-security-reviewer", AI])
        self.assertIn("source: code-security-reviewer disabled", " ".join(report["not_checked"]))
        self.assertIn("ai: runtime omitted", report["not_checked"])
        self.assertIn("Sequential fallback", report["sequential_fallback"])
        called.clear()
        missing = team_report({k: v for k, v in self.roles.items() if k != AI},
                              scope, REVISION, FILES, reviewer, ready=True)
        self.assertIn("AI security was not assessed", " ".join(missing["not_checked"]))
        self.assertEqual(called, [("mobile-security-reviewer", REVISION, FILES)])
        called.clear()
        disabled = team_report(self.roles, scope, REVISION, FILES, reviewer, ready=False)
        self.assertFalse(called)
        self.assertIn("Sequential fallback", disabled["sequential_fallback"])

    def test_reads_immutable_git_blobs_without_materializing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            env = {"PATH": os.defpath, "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                   "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}
            subprocess.run(["git", "init", "-q", tmp], env=env, check=True)
            path = target / "title.py"
            path.write_text(FILES["title.py"], encoding="utf-8")
            for args in (["add", "title.py"], ["commit", "-qm", "Fixture"]):
                subprocess.run(["git", "-C", tmp, *args], env=env, check=True)
            revision = subprocess.check_output(["git", "-C", tmp, "rev-parse", "HEAD"], env=env, text=True).strip()
            path.write_text("# local changes\n", encoding="utf-8")
            self.assertEqual(snapshot(target, revision, {"mobile": ["title.py"]}, env), (revision, FILES))
            with self.assertRaises(ValueError):
                snapshot(target, revision, {"mobile": ["../title.py"]}, env)
