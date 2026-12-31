from hashlib import sha256
from pathlib import Path
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import unittest

from codex_review import AI, LEAD, FINDING_FIELDS, register, role_references, snapshot, team_report
from codex_session import AppServer, cli_output, write_report
from codex_static import ReadScope, RunLimit

ROOT = Path(__file__).resolve().parents[1]
REVISION = "a" * 40
FILES = {"title.py": 'def title():\n    return "Synthetic review fixture"\n'}
READ = {"path": "title.py", "status": "read", "sha256": sha256(FILES["title.py"].encode()).hexdigest()}
FINDING = {**dict.fromkeys(FINDING_FIELDS, "synthetic example"), "control": "Authorization",
           "path": "title.py", "line": 1, "severity": "Low", "confidence": "High"}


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
                self.assertFalse(reader.execute({**request, "callId": "denied", "namespace": "other"})["success"])
                with self.assertRaises(RunLimit):
                    reader.execute(request)

    def test_scoped_dispatch_deduplication_and_gaps(self):
        called = []

        def reviewer(name, role, revision, files):
            called.append((name, revision, files))
            self.assertTrue(role["skills"])
            return {
                "status": "completed",
                "answer": json.dumps({"findings": [FINDING], "not_checked": ["runtime omitted"]}),
                "evidence": [READ],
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

    def test_completed_role_needs_valid_fields_and_matching_read_evidence(self):
        files = {**FILES, "unread.py": "pass\n"}

        def report(findings, evidence):
            result = {"status": "completed", "evidence": evidence,
                      "answer": json.dumps({"findings": findings, "not_checked": []})}
            return team_report(self.roles, {"mobile": list(files)}, REVISION, files,
                               lambda *_: result, ready=True)

        absent = report([FINDING], [{**READ, "sha256": "0" * 64}])
        self.assertFalse(absent["findings"])
        self.assertTrue(any("title.py" in gap and "unread.py" in gap for gap in absent["not_checked"]))
        malformed = report([{**FINDING, "severity": "invented"}], [READ])
        self.assertFalse(malformed["findings"])
        self.assertTrue(any("malformed structured review" in gap for gap in malformed["not_checked"]))
        distinct = report([FINDING, {**FINDING, "severity": "Medium"}, {**FINDING, "line": 3}], [READ])
        self.assertEqual([f["severity"] for f in distinct["findings"]], ["Low", "Medium"])

    def test_role_references_include_skill_resources_with_original_bytes(self):
        plugin, name = "code-security-skills", "example"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skills" / name / "SKILL.md"
            references = skill.parent / "references"
            references.mkdir(parents=True)
            skill.write_bytes(b"See references/fixture.md\r\n")
            (references / "fixture.md").write_bytes(b"Synthetic reference\r\n")
            catalog = [{"name": f"{plugin}:{name}", "enabled": True, "path": str(skill),
                        "pluginId": f"{plugin}@agent-security-playbook"}]
            files, required = role_references({"plugin": plugin, "skills": [f"{plugin}:{name}"]}, root, catalog)
            self.assertEqual(required, ["bundle/skills/example/SKILL.md"])
            self.assertEqual(files["bundle/skills/example/references/fixture.md"], "Synthetic reference\r\n")

    def test_reads_immutable_git_blobs_without_materializing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            env = {"PATH": os.defpath, "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                   "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}
            subprocess.run(["git", "init", "-q", tmp], env=env, check=True)
            path = target / "title.py"
            path.write_text(FILES["title.py"], encoding="utf-8")
            subdir = target / "nested"
            subdir.mkdir()
            (subdir / "data.txt").write_bytes(b"one\r\ntwo\r\n")
            (target / "link.py").symlink_to("title.py")
            for args in (["add", "."], ["commit", "-qm", "Fixture"]):
                subprocess.run(["git", "-C", tmp, *args], env=env, check=True)
            revision = subprocess.check_output(["git", "-C", tmp, "rev-parse", "HEAD"], env=env, text=True).strip()
            path.write_text("# local changes\n", encoding="utf-8")
            self.assertEqual(snapshot(target, revision, {"mobile": ["title.py"]}, env), (revision, FILES))
            self.assertEqual(snapshot(target, revision, {"mobile": ["nested/data.txt"]}, env)[1],
                             {"nested/data.txt": "one\r\ntwo\r\n"})
            for invalid in ("../title.py", "link.py", "nested"):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    snapshot(target, revision, {"mobile": [invalid]}, env)
            with self.assertRaises(subprocess.CalledProcessError):
                snapshot(subdir, revision, {"mobile": ["title.py"]}, env)

    def test_transport_rejects_truncated_frame_and_reaps_process(self):
        command = [sys.executable, "-c", "print('{\"status\":\"ok\"}', end='', flush=True)"]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "Incomplete Codex transport frame"):
                with AppServer(command, tmp, {}, timeout=5) as server:
                    server.receive()
            self.assertIsNotNone(server.proc.returncode)

    def test_transport_deadline_interrupts_blocked_write(self):
        command = [sys.executable, "-c", "import time; time.sleep(30)"]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(OSError):
                with AppServer(command, tmp, {}, timeout=0.2) as server:
                    server.transport.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
                    server.send(fixture="a" * 1_000_000)
            self.assertTrue(server.expired.is_set())
            self.assertLess(server.proc.returncode, 0)

    def test_timed_out_cli_terminates_its_child(self):
        fixture = "import socket, sys, time; s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); time.sleep(30)"
        launcher = "import subprocess, sys; subprocess.Popen(sys.argv[1:]).wait()"
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as listener:
            path = str(Path(tmp) / "fixture.sock")
            listener.bind(path)
            listener.listen()
            listener.settimeout(3)
            command = [sys.executable, "-c", launcher, sys.executable, "-c", fixture, path]
            with self.assertRaises(subprocess.TimeoutExpired):
                cli_output(command, tmp, {}, timeout=1)
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(3)
                self.assertEqual(connection.recv(1), b"")

    def test_report_is_private_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            write_report(path, {"fixture": "first"})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                write_report(path, {"fixture": "second"})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"fixture": "first"})
