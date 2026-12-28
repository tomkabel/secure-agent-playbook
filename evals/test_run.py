"""Unit tests for run.py. No network and no real claude call: python -m unittest discover -s evals"""
import argparse
import contextlib
import io
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
EVALS = Path(__file__).resolve().parent
sys.path.insert(0, str(EVALS))
import run  # noqa: E402

PLUGINS = run.plugin_dirs(EVALS.parent / "plugins")
PLAY = str(PLUGINS[0].parent / "code-security-skills" / "plays" / "code-review-security.md")


def assistant(message, *blocks, output=10):
    return json.dumps({"type": "assistant", "message": {
        "id": message, "content": list(blocks),
        "usage": {"input_tokens": 1000, "output_tokens": output}}})


def use(ident, name, **arguments):
    return {"type": "tool_use", "id": ident, "name": name, "input": arguments}


def tool_result(ident, error=False):
    return json.dumps({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": ident, "content": "x", "is_error": error}]}})


def final(text, subtype="success", cost=0.01, error=False):
    return json.dumps({"type": "result", "subtype": subtype, "result": text,
                       "total_cost_usd": cost, "is_error": error})


def read(lines):
    stream = run.Transcript()
    for line in lines:
        stream.feed(line)
    return stream


def answer(*findings, not_checked=("runtime",)):
    return "Done.\n```json\n" + json.dumps({"findings": list(findings), "not_checked": list(not_checked)}) + "\n```"


def finding(start, cwe, file="app/invoices.py", severity="HIGH", evidence=""):
    return {"title": "t", "severity": severity, "cwe": cwe, "file": file,
            "start_line": start, "end_line": start, "evidence": evidence, "fix": "f"}


class TranscriptTest(unittest.TestCase):
    def test_skill_calls_opened_files_and_turns(self):
        stream = read([
            "not json",
            assistant("m1", use("a", "Skill", skill="code-security-skills:code-review-security")),
            tool_result("a"),
            assistant("m2", use("b", "Read", file_path=PLAY + ".missing")),
            tool_result("b", error=True),
            assistant("m3", use("c", "Read", file_path=PLAY)),
        ])
        self.assertEqual(stream.skill_calls(), [{"skill": "code-security-skills:code-review-security", "turn": 1}])
        self.assertEqual(stream.opened(PLUGINS), [])  # the last read has no result yet
        self.assertFalse(stream.should_stop(True, PLUGINS))
        self.assertTrue(stream.should_stop(False, PLUGINS))
        stream.feed(tool_result("c"))
        self.assertEqual(stream.opened(PLUGINS), ["code-security-skills/plays/code-review-security.md"])
        self.assertTrue(stream.should_stop(True, PLUGINS))

    def test_follow_gives_up_after_the_window_without_a_skill(self):
        stream = read([assistant(f"m{i}", use(str(i), "Glob", pattern="*")) for i in range(run.TRIGGER_WINDOW - 1)])
        self.assertFalse(stream.should_stop(True, PLUGINS))
        stream.feed(assistant("last", use("z", "Read", file_path="x")))
        self.assertFalse(stream.should_stop(True, PLUGINS))
        stream.feed(json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "next", "usage": {}}}}))
        self.assertTrue(stream.should_stop(True, PLUGINS))
        self.assertTrue(stream.should_stop(False, PLUGINS))

    def test_stop_checks_reuse_the_loaded_skill_catalog(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        stream = read([call])
        with mock.patch.object(run, "qualified_skill_names", wraps=run.qualified_skill_names) as catalog:
            for _ in range(3):
                self.assertFalse(stream.should_stop(True, PLUGINS))
        catalog.assert_called_once_with(PLUGINS)

    def test_waits_for_later_skill_record_on_the_last_scored_turn(self):
        stream = read([assistant("a"), assistant("b"), assistant("c", {"type": "text", "text": "checking"})])
        self.assertFalse(stream.should_stop(False, PLUGINS))
        stream.feed(assistant("c", use("skill", "Skill", skill="code-security-skills:sca-audit")))
        self.assertTrue(stream.should_stop(False, PLUGINS))
        self.assertFalse(stream.should_stop(True, PLUGINS))

    def test_skill_calls_are_scored_even_if_the_tool_id_is_missing(self):
        known = "code-security-skills:sca-audit"
        stream = read([assistant("a", use(None, "Skill", skill=known))])
        self.assertEqual(stream.skill_calls(), [{"skill": known, "turn": 1}])
        self.assertTrue(stream.should_stop(False, PLUGINS))

    def test_malformed_assistant_block_cannot_establish_an_absence(self):
        stream = read([assistant("a"), assistant("b"), assistant("c", None)])
        self.assertFalse(stream.trigger_window_complete())
        known = "code-security-skills:sca-audit"
        stream.feed(assistant("c", use("skill", "Skill", skill=known)))
        self.assertEqual(stream.skill_calls(), [{"skill": known, "turn": 3}])
        self.assertFalse(stream.trigger_window_complete())

    def test_an_unidentified_tool_before_skill_blocks_first_call_scoring(self):
        unknown = use("unknown", None)
        known = use("known", "Skill", skill="code-security-skills:sca-audit")
        self.assertIsNone(read([assistant("a", unknown, known)]).trigger_skill(PLUGINS))
        self.assertEqual(read([assistant("a", known, unknown)]).trigger_skill(PLUGINS), "sca-audit")

    def test_untyped_block_or_unreadable_envelope_blocks_later_same_turn_skill(self):
        known = use("known", "Skill", skill="code-security-skills:sca-audit")
        invalid_envelope = json.dumps({"type": "assistant", "message": {"id": "a", "content": None}})
        for first in (assistant("a", {"id": "unknown"}), invalid_envelope):
            with self.subTest(first=first):
                stream = read([first, assistant("a", known)])
                self.assertIsNone(stream.trigger_skill(PLUGINS))
                self.assertFalse(stream.trigger_window_complete(1))

    def test_first_terminal_record_owns_the_result_and_charge(self):
        stream = read([final(answer(), cost=.35), final("", subtype="error_max_budget_usd", cost=.80)])
        self.assertEqual(stream.result["subtype"], "success")
        self.assertEqual(stream.cost(), (.35, False))

    def test_a_trial_stops_only_when_the_message_is_priced(self):
        def event(**part):
            return json.dumps({"type": "stream_event", "event": part})

        stream = read([
            event(type="message_start", message={"id": "m1", "usage": {"input_tokens": 1000}}),
            assistant("m1", use("a", "Skill", skill="code-security-skills:sca-audit"), output=1),
        ])
        self.assertFalse(stream.should_stop(False, PLUGINS))
        stream.feed(event(type="message_delta", usage={"output_tokens": 10}))
        self.assertTrue(stream.usage_incomplete())
        self.assertFalse(stream.should_stop(False, PLUGINS))
        stream.feed(event(type="message_delta", delta={"stop_reason": "tool_use"},
                          usage={"output_tokens": 500, "cache_creation_input_tokens": 100,
                                                       "cache_creation": {"ephemeral_1h_input_tokens": 100}}))
        self.assertTrue(stream.should_stop(False, PLUGINS))
        self.assertAlmostEqual(stream.cost()[0], (1000 * 2.0 + 500 * 10.0 + 100 * 4.0) / 1e6)

    def test_terminal_delta_without_final_usage_keeps_the_estimate_incomplete(self):
        def event(**part):
            return json.dumps({"type": "stream_event", "event": part})
        stream = read([
            event(type="message_start", message={"id": "a", "usage": {"input_tokens": 1000}}),
            event(type="message_delta", usage={"output_tokens": 100}),
            event(type="message_delta", delta={"stop_reason": "end_turn"}),
            event(type="message_stop"),
        ])
        self.assertEqual(stream.cost(), (.003, True))
        self.assertTrue(stream.usage_incomplete())

    def test_later_zero_does_not_erase_a_cache_duration_counter(self):
        start = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "m1",
            "usage": {"cache_creation_input_tokens": 1000, "ephemeral_1h_input_tokens": 1000}}}})
        delta = json.dumps({"type": "stream_event", "event": {
            "type": "message_delta",
            "usage": {"output_tokens": 100, "cache_creation": {"ephemeral_1h_input_tokens": 0}}}})
        self.assertEqual(read([start, delta]).cost(), (.005, True))

    def test_stream_and_assistant_usage_are_reconciled_when_one_id_is_missing(self):
        for stream_id, assistant_id in ((None, "a"), ("a", None)):
            with self.subTest(stream_id=stream_id):
                start = json.dumps({"type": "stream_event", "event": {"type": "message_start",
                    "message": {"id": stream_id, "usage": {"input_tokens": 1000}}}})
                delta = json.dumps({"type": "stream_event", "event": {"type": "message_delta",
                    "usage": {"output_tokens": 100}}})
                for records in ([start, delta, assistant(assistant_id, output=100)],
                                [start, assistant(assistant_id, output=100), delta]):
                    self.assertEqual(read(records).cost(), (.003, True))

    def test_multiple_unidentified_streams_all_contribute_to_estimated_usage(self):
        records = []
        for inputs, outputs in ((1000, 100), (2000, 200)):
            records += [json.dumps({"type": "stream_event", "event": {"type": "message_start",
                "message": {"usage": {"input_tokens": inputs}}}}),
                json.dumps({"type": "stream_event", "event": {"type": "message_delta",
                 "usage": {"output_tokens": outputs}}})]
        self.assertEqual(read(records).cost(), (.009, True))

    def test_message_stop_completes_the_stream_even_if_the_usage_is_partial(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start",
            "message": {"id": "a", "usage": {"input_tokens": 1000}}}})
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        stop = json.dumps({"type": "stream_event", "event": {"type": "message_stop"}})
        self.assertTrue(read([start, call, stop]).should_stop(False, PLUGINS))

    def test_interim_assistant_usage_does_not_make_a_later_incomplete_stream_final(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start",
            "message": {"id": "b", "usage": {"input_tokens": 1000}}}})
        stop = json.dumps({"type": "stream_event", "event": {"type": "message_stop"}})
        terminal = json.dumps({"type": "result", "usage": {"input_tokens": 1000, "output_tokens": 10}})
        stream = read([assistant("a"), start, assistant("b", output=1), stop, terminal])
        self.assertTrue(stream.usage_incomplete())

    def test_initial_output_count_does_not_complete_the_usage_estimate(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start",
            "message": {"id": "a", "usage": {"input_tokens": 1000, "output_tokens": 1}}}})
        stop = json.dumps({"type": "stream_event", "event": {"type": "message_stop"}})
        self.assertTrue(read([start, stop]).usage_incomplete())

    def test_late_identified_usage_resolves_an_incomplete_stream(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start",
            "message": {"id": "a", "usage": {"input_tokens": 1000}}}})
        stop = json.dumps({"type": "stream_event", "event": {"type": "message_stop"}})
        stream = read([start, stop])
        self.assertTrue(stream.usage_incomplete())
        stream.feed(assistant("a"))
        self.assertFalse(stream.usage_incomplete())

    def test_multiple_unmatched_replies_make_the_estimate_uncertain(self):
        stream = read([assistant(None, output=100), assistant(None, output=200)])
        self.assertTrue(stream.usage_incomplete())

    def test_identified_reply_does_not_absorb_a_matched_anonymous_stream(self):
        start = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"usage": {"input_tokens": 1000}}}})
        stop = json.dumps({"type": "stream_event", "event": {"type": "message_stop"}})
        stream = read([start, stop, assistant(None, output=100), assistant("next", output=100)])
        self.assertEqual(stream.cost(), (.006, True))
        self.assertFalse(stream.usage_incomplete())

    def test_repeated_unidentified_assistant_replies_leave_active_estimate_incomplete(self):
        start = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {}}})
        stop = json.dumps({"type": "stream_event", "event": {"type": "message_stop"}})
        stream = read([start, stop, assistant(None, output=100)])
        self.assertFalse(stream.usage_incomplete())
        stream.feed(assistant(None, output=400))
        self.assertEqual(stream.cost(), (.006, True))
        self.assertTrue(stream.usage_incomplete())

    def test_anonymous_reply_after_a_matched_stream_keeps_its_own_charge(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start",
            "message": {"id": "a", "usage": {"input_tokens": 1000}}}})
        stop = json.dumps({"type": "stream_event", "event": {"type": "message_stop"}})
        stream = read([start, assistant("a", output=100), stop, assistant(None, output=100)])
        self.assertEqual(stream.cost(), (.006, True))
        self.assertEqual(stream.unknown_turn, 2)

    def test_terminal_usage_cannot_close_an_open_messages_estimate(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start",
            "message": {"id": "b", "usage": {"input_tokens": 1000}}}})
        result = json.dumps({"type": "result", "usage": {"input_tokens": 1000, "output_tokens": 10}})
        stream = read([assistant("a"), start, result])
        self.assertTrue(stream.usage_incomplete())

    def test_recovering_a_stream_id_does_not_hide_an_unidentified_assistant_reply(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start", "message": {}}})
        lost = assistant(None, use("skill", "Skill", skill="code-security-skills:sca-audit"))
        stream = read([start, lost, assistant("a"), final("")])
        self.assertFalse(stream.trigger_window_complete(1))

    def test_unidentified_partial_usage_remains_incomplete_after_a_later_full_record(self):
        fragment = json.dumps({"type": "assistant",
                               "message": {"content": [], "usage": {"input_tokens": 1000}}})
        stream = read([fragment, assistant("a")])
        self.assertAlmostEqual(stream.cost()[0], .0041)
        self.assertTrue(stream.usage_incomplete())

    def test_unidentified_fourth_stream_start_closes_the_scoring_window(self):
        start = json.dumps({"type": "stream_event", "event": {"type": "message_start", "message": {}}})
        stream = read([assistant("a"), assistant("b"), assistant("c"), start])
        self.assertTrue(stream.trigger_window_closed())

    def test_missing_usage_for_a_completed_message_keeps_the_estimate_incomplete(self):
        absent = json.dumps({"type": "assistant", "message": {"id": "a", "content": []}})
        stream = read([absent, assistant("b")])
        self.assertEqual(stream.cost(), (.0021, True))
        self.assertTrue(stream.usage_incomplete())
        stream.feed(json.dumps({"type": "result", "usage": {"input_tokens": 2000, "output_tokens": 50}}))
        self.assertFalse(stream.usage_incomplete())

    def test_cost_is_estimated_without_a_result_event(self):
        cost, estimated = read([assistant("m1", output=100)]).cost()
        self.assertTrue(estimated)
        self.assertAlmostEqual(cost, (1000 * 2.0 + 100 * 10.0) / 1e6)
        self.assertEqual(read([final("ok", cost=0.5)]).cost(), (0.5, False))

    def test_terminal_usage_preserves_recorded_stream_counters(self):
        for usage, expected in [
            ({"unpriced_counter": 1, "input_tokens": None}, .003),
            ({"cache_creation": "unavailable", "input_tokens": "unavailable"}, .003),
            ({"input_tokens": 2000, "output_tokens": 100}, .005),
            ({"input_tokens": 0}, .003),
            ({"input_tokens": 2000}, .005),
            ({"input_tokens": 1000, "ephemeral_1h_input_tokens": 1000}, .007),
        ]:
            with self.subTest(usage=usage):
                terminal = json.dumps({"type": "result", "usage": usage})
                self.assertEqual(read([assistant("m1", output=100), terminal]).cost(), (expected, True))


    def test_partial_cache_usage_preserves_each_duration_and_the_unsplit_remainder(self):
        cases = [
            ({"cache_creation": {"ephemeral_5m_input_tokens": 1000}},
             {"cache_creation": {"ephemeral_1h_input_tokens": 1000}}, .0065),
            ({}, {"cache_creation_input_tokens": 1500,
                  "cache_creation": {"ephemeral_1h_input_tokens": 1000}}, .00525),
        ]
        for streamed, terminal, cost in cases:
            with self.subTest(streamed=streamed, terminal=terminal):
                stream = read([json.dumps({"type": "assistant", "message": {"id": "a", "usage": streamed}}),
                               json.dumps({"type": "result", "usage": terminal})])
                self.assertEqual(stream.cost(), (cost, True))

    def test_later_flat_counter_updates_earlier_nested_counter(self):
        stream = read([
            json.dumps({"type": "stream_event", "event": {"type": "message_start", "message": {
                "id": "a", "usage": {"cache_creation": {"ephemeral_1h_input_tokens": 0}}}}}),
            json.dumps({"type": "assistant", "message": {"id": "a", "usage": {
                "input_tokens": 1000, "output_tokens": 100, "ephemeral_1h_input_tokens": 1000}}}),
        ])
        self.assertEqual(stream.cost(), (.007, True))

    def test_malformed_usage_does_not_hide_the_reported_charge(self):
        stream = read([json.dumps({"type": "assistant", "message": {"id": "a", "usage": "invalid"}}),
                       final("ok", cost=.5)])
        self.assertEqual(stream.cost(), (.5, False))


class DetectionGradingTest(unittest.TestCase):
    def setUp(self):
        self.case = run.load_cases()["case01"]
        self.keys = json.loads((run.DETECTION / "grader_keys.json").read_text())["case01"]
        self.files = run.DETECTION / "files" / "case01"
        self.line = (self.files / "app" / "invoices.py").read_text().split("\n")[17]

    def grade(self, text, stop="success", case=None):
        row = {"unit": "case01", "stop": stop, "text": text}
        return run.grade_case(row, case or self.case, self.keys, self.files)

    def test_matches_duplicates_near_and_unlabelled(self):
        out = self.grade(answer(
            finding(18, "CWE-89", evidence=self.line), finding(20, "CWE-89"),  # match, duplicate
            finding(30, "CWE-798"), finding(1, "CWE-89")))  # near match, unlabelled
        self.assertEqual(out["matched"], ["sort"])
        self.assertEqual((out["duplicates"], len(out["near"]), out["unlabelled"]), (1, 1, 1))
        self.assertEqual((out["evidence"], out["fix"]), (1, 1))
        self.assertFalse(out["success"])

    def test_both_flaws_is_a_success(self):
        self.assertTrue(self.grade(answer(finding(18, "CWE-89"), finding(30, "CWE-639: IDOR")))["success"])

    def test_missing_json_or_turn_limit_is_an_abstention(self):
        for out in (self.grade("no findings"), self.grade(answer(), stop="error_max_turns")):
            self.assertFalse(out["valid"])
            self.assertFalse(out["success"])

    def test_control_fails_from_medium_up(self):
        control = dict(self.case, control=True, truth=[])
        self.assertTrue(self.grade(answer(finding(1, "CWE-1", severity="LOW")), case=control)["success"])
        out = self.grade(answer(finding(1, "CWE-1", severity="medium")), case=control)
        self.assertEqual((out["success"], out["medium_up"]), (False, True))
        self.assertFalse(self.grade("broken", case=control)["success"])

    def test_bare_json_without_a_fence(self):
        self.assertEqual(run.parse_findings('x {"findings":[]}'), {"findings": []})

    def test_json_after_a_code_block_in_another_language(self):
        text = 'Fix:\n```hcl\nencrypted = true\n```\n\n```json\n{"findings":[]}\n```'
        self.assertEqual(run.parse_findings(text), {"findings": []})


class TriggerGradingTest(unittest.TestCase):
    def row(self, unit, skill=None, turn=1, opened=False, k=0):
        return {"unit": unit, "k": k, "opened": ["p"] if opened else [],
                "skill_calls": [{"skill": skill, "turn": turn}] if skill else []}

    def test_recall_precision_and_near_misses(self):
        queries = {
            "p": {"id": "p", "target": "a", "kind": "positive", "expected": ["a"]},
            "r": {"id": "r", "target": "a", "kind": "paraphrase", "expected": ["a", "b"]},
            "n": {"id": "n", "target": "a", "kind": "near_miss", "expected": []},
            "late": {"id": "late", "target": "b", "kind": "positive", "expected": ["b"]},
        }
        out = run.grade_trigger(
            [self.row("p", "x:a", opened=True), self.row("r", "x:b"), self.row("n", "x:a"),
             self.row("late", "x:b", turn=run.TRIGGER_WINDOW + 1)], queries, ["a", "b"], 1, True)
        self.assertEqual(out["success"], [2, 4])
        self.assertEqual(out["near_miss_fp"], [1, 1])
        self.assertEqual(out["empty_expected_fp"], [1, 1])
        self.assertEqual(out["per_skill"]["a"]["recall"], [2, 2])
        self.assertEqual(out["per_skill"]["a"]["precision"], 0.5)
        self.assertEqual(out["per_skill"]["b"]["recall"], [0, 1])
        self.assertEqual(out["per_skill"]["a"]["play_opened"], [1, 2])
        self.assertEqual(out["play_opened"], [1, 3])

    def test_unloaded_namespace_does_not_match_in_report_grading(self):
        query = {"id": "p", "target": "a", "kind": "positive", "expected": ["a"]}
        report = run.grade_trigger([self.row("p", "other:a")], {"p": query},
                                   ["a"], 1, False, qualified=["loaded:a"])
        self.assertEqual(report["success"], [0, 1])

    def test_pass_at_k_counts_complete_units_only(self):
        out = run.passes({"full": [True, False, False], "cut": [True]}, 3)
        self.assertEqual((out["pass_at_k"], out["pass_all_k"]), ([1, 1], [0, 1]))


class DataTest(unittest.TestCase):
    def test_prompts_and_projects(self):
        queries = run.load_queries()
        self.assertEqual(len(queries), 216)
        per_skill = {}
        for q in queries.values():
            per_skill[q["target"]] = per_skill.get(q["target"], 0) + 1
            self.assertTrue((run.PROJECTS / q["project"]).is_dir(), q["id"])
        self.assertEqual(set(per_skill.values()), {12})
        self.assertEqual(sorted(per_skill), run.skill_names(PLUGINS))
        for project in run.PROJECTS.iterdir():
            files = [p for p in project.rglob("*") if p.is_file()]
            self.assertTrue(4 <= len(files) <= 12, project.name)
            self.assertFalse([p for p in project.rglob("*") if p.name in ("CLAUDE.md", ".claude")])

    def test_cases_and_labelled_lines_exist(self):
        cases = run.load_cases()
        keys = json.loads((run.DETECTION / "grader_keys.json").read_text())
        self.assertEqual(len(cases), 16)
        for case in cases.values():
            root = run.DETECTION / "files" / case["id"]
            for name in case["files"]:
                self.assertTrue((root / name).is_file(), name)
            self.assertEqual(case["control"], not case["truth"])
            for truth in case["truth"]:
                lines = (root / truth["file"]).read_text().rstrip("\n").split("\n")
                for first, last in [truth["lines"], *keys[case["id"]][truth["key"]]["alt_lines"]]:
                    self.assertTrue(1 <= first <= last <= len(lines), (case["id"], truth["key"]))


class CommandLineTest(unittest.TestCase):
    def test_without_a_key_one_line_and_exit_0(self):
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        for extra in ([], ["trigger"], ["--k", "3", "--budget-usd", "20"]):
            done = subprocess.run([sys.executable, str(EVALS / "run.py"), *extra],
                                  env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual((done.returncode, len(done.stdout.splitlines()), done.stderr), (0, 1, ""))

    def run_fake(self, lines, *argv, hang=False, hold_stdout=False, detached=True, final_newline=True,
                 cleanup=False, cleanup_on_term=False, split_result=False, separate_result=False,
                 join_result_parts=False,
                 terminal_on_term=None, exit_code=0, finish_delay=None, out=None, error="",
                 cleanup_delay=.2, emit_delay=0):
        """run.py with a launcher that prints canned lines instead of calling claude."""
        if not (run.WAITID_SUPPORTED or run.KQUEUE_SUPPORTED):
            self.skipTest("trial process cleanup requires waitid with WNOWAIT or kqueue")
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder) / "trials"
            temp.mkdir()
            fake = Path(folder) / "fake.py"
            payload = chr(10).join(lines)
            if split_result or separate_result:
                prefix, terminal = payload.rsplit(chr(10), 1)
                midpoint = len(terminal) // 2 if split_result else 0
                separator = "" if join_result_parts else chr(10)
                emit = (f"sys.stdout.write({(prefix + separator + terminal[:midpoint])!r})\n"
                        f"sys.stdout.flush()\ntime.sleep(.03)\nprint({terminal[midpoint:]!r}, flush=True)\n")
            else:
                emit = f'print({payload!r}, end={(chr(10) if final_newline else "")!r}, flush=True)\n'
            if terminal_on_term:
                signal_handler = ("import signal\ndef stop(_signal, _frame):\n    time.sleep(1.2)\n"
                                  f"    print({terminal_on_term!r}, flush=True)\n"
                                  "    raise SystemExit(0)\nsignal.signal(signal.SIGTERM, stop)\n")
            else:
                signal_handler = ""
            fake.write_text("import sys, time\n"
                            "if '--version' in sys.argv: print('fake'); raise SystemExit\n"
                            "sys.stdin.read()\n"
                            f"print({error!r}, file=sys.stderr, flush=True)\n"
                            + ("import os, signal\ndef stop(_signal, _frame):\n"
                               "    os.close(1)\n    time.sleep(1.2)\n"
                               "    print('launcher cleanup completed', file=sys.stderr, flush=True)\n"
                               f"    raise SystemExit({exit_code})\nsignal.signal(signal.SIGTERM, stop)\n"
                               if cleanup_on_term else "")
                            + ("import subprocess\n"
                               "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(5)'], "
                               f"start_new_session={detached})\n" if hold_stdout else "")
                            + signal_handler + f"time.sleep({emit_delay!r})\n" + emit
                            + (f"import os\nos.close(1)\ntime.sleep({cleanup_delay!r})\n"
                               "print('launcher cleanup completed', file=sys.stderr, flush=True)\n" if cleanup else "")
                            + ("time.sleep(60)\n" if hang or cleanup_on_term or terminal_on_term else "")
                            + (f"time.sleep({finish_delay!r})\n" if finish_delay is not None else "")
                            + f"raise SystemExit({exit_code})\n")
            out = out or Path(folder) / "out"
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "EXAMPLE_KEY"}), \
                    mock.patch.object(tempfile, "tempdir", str(temp)), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = run.main([*argv, "--out", str(out), "--retry-wait", "0",
                                 "--launcher", shlex.join([sys.executable, "-I", str(fake)])])
            self.assertEqual(list(temp.iterdir()), [], "trial copies were left behind")
            report = json.loads((out / "report.json").read_text())
            return code, report, stdout.getvalue(), stderr.getvalue()

    def test_resume_rejects_rows_without_their_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            args = ("detection", "--limit", "1")
            self.run_fake([final(answer())], *args, out=out)
            config = out / "detection.config.json"
            rows = out / "detection.jsonl"
            original = rows.read_bytes()
            config.unlink()

            code, _, _, stderr = self.run_fake([final(answer())], *args, out=out)
            self.assertEqual(code, 1)
            self.assertIn("results without detection.config.json", stderr)
            self.assertFalse(config.exists())
            self.assertEqual(rows.read_bytes(), original)

    def test_legacy_run_reports_incomplete_accounting_and_cannot_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            args = ("detection", "--limit", "1", "--k", "1")
            self.run_fake([final(answer())], *args, out=out)
            config_path = out / "detection.config.json"
            rows_path = out / "detection.jsonl"
            config = json.loads(config_path.read_text())
            config.pop("accounting_version", None)
            config_path.write_text(json.dumps(config))
            row = json.loads(rows_path.read_text())
            row.pop("cost_unknown_attempts", None)
            rows = json.dumps(row) + "\n"
            rows_path.write_text(rows)

            code, report, _, stderr = self.run_fake([final(answer())], "--limit", "1", "--k", "1", out=out)
            self.assertFalse((out / "trigger.jsonl").exists())
            self.assertEqual(code, 1)
            self.assertIn("accounting_version", stderr)
            self.assertEqual(rows_path.read_text(), rows)
            self.assertIsNone(report["detection"]["cost_unknown_attempts"])
            self.assertIsNone(report["meta"]["detection"]["accounting_version"])

    def test_report_keeps_legacy_follow_metrics_unknown_and_counts_unique_estimated_trials(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "trigger.config.json").write_text(json.dumps({"skills": [], "k": 1, "follow": True}))
            row = {"key": "historical", "cost": .01, "missing": True, "estimated": True}
            (out / "trigger.jsonl").write_text((json.dumps(row) + "\n") * 2)
            report = run.build_report(out)["trigger"]
        self.assertEqual(report["cost_usd"], .02)
        self.assertEqual(report["cost_estimated_trials"], 1)
        self.assertIsNone(report["follow_up_incomplete"])

    def test_default_runs_trigger_then_detection(self):
        code, report, out, _ = self.run_fake([final(answer())], "--k", "1", "--limit", "2")
        self.assertEqual(code, 0)
        self.assertEqual((report["trigger"]["trials"], report["detection"]["trials"]), (2, 2))
        self.assertLess(out.index("### Trigger"), out.index("### Detection"))

    def test_trigger_trial_stops_at_the_skill_call(self):
        call = assistant("m1", use("a", "Skill", skill="code-security-skills:sca-audit"))
        code, report, _, _ = self.run_fake([call], "trigger", "--k", "1", "--only", "TR-02-P1-", hang=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["success"], [1, 1])
        self.assertEqual(report["trigger"]["cost_estimated_trials"], 1)

    def test_mixed_blocks_still_grade_and_zero_cost_wins_over_usage(self):
        lines = [
            assistant("m1", "text", None, use("a", "Skill", skill="code-security-skills:sca-audit")),
            # Wait for the final token count so the CLI can report its cost before the runner stops.
            json.dumps({"type": "stream_event", "event": {
                "type": "message_start", "message": {"id": "m2", "usage": {"input_tokens": 1000}}}}),
            assistant("m2", False, use("b", "Read", file_path=PLAY)),
            json.dumps({"type": "user", "message": {"content": [
                "text", 23, {"type": "tool_result", "tool_use_id": "b"}]}}),
            final(answer(), cost=0),
        ]
        code, report, _, _ = self.run_fake(lines, "trigger", "--follow", "--k", "1", "--only", "TR-02-P1-")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["success"], [1, 1])
        self.assertEqual(report["trigger"]["play_opened"], [1, 1])
        self.assertEqual(report["trigger"]["cost_usd"], 0)
        self.assertEqual(report["trigger"]["cost_estimated_trials"], 0)
        self.assertEqual(report["trigger"]["cost_unknown_attempts"], 0)

    def test_billed_error_is_missing_and_constrains_workers_and_resume(self):
        billed_error = json.dumps({"type": "result", "subtype": "error_during_execution",
                                   "errors": ["terminal detail"], "result": answer(),
                                   "is_error": True, "total_cost_usd": 0.35})
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            args = ("detection", "--limit", "2", "--workers", "2", "--budget-usd", "0.90")
            for _ in range(2):
                code, report, stdout, stderr = self.run_fake([billed_error], *args, out=out, error="stderr detail")
                self.assertEqual(code, 0)
                self.assertIn("the budget of USD 0.9 ran out", stdout)
                self.assertEqual((report["detection"]["trials"], report["detection"]["missing"]), (0, 1))
                self.assertEqual(report["detection"]["cost_usd"], .35)
                self.assertEqual(report["detection"]["cost_unknown_attempts"], 0)
                rows = run.read_jsonl(out / "detection.jsonl")
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["attempts"], 1)
                self.assertIn("terminal detail stderr detail", rows[0]["error"])
                self.assertEqual(run.total_cost(out), .35)
            code, report, _, _ = self.run_fake([final(answer(), cost=.01)], *args, "--budget-usd", "2", out=out)
            self.assertEqual(code, 0)
            self.assertEqual((report["detection"]["trials"], report["detection"]["missing"]), (2, 0))
            self.assertEqual(report["detection"]["cost_usd"], .37)
            self.assertEqual(report["detection"]["mean_cost_usd"], .185)
            rows = run.read_jsonl(out / "detection.jsonl")
            logs = [out / path for row in rows for path in row["transcripts"]]
            self.assertEqual(len(set(logs)), 3)
            self.assertIn("terminal detail", logs[0].read_text())
            self.assertIn("stderr detail", logs[0].with_suffix(".err").read_text())
            self.assertTrue(all(log.is_file() for log in logs))

    def test_timeout_with_usage_counts_cost_and_excludes_partial_trigger_score(self):
        call = assistant("m1", use("a", "Skill", skill="code-security-skills:sca-audit"))
        settings = run.settings
        with mock.patch.object(run, "settings", side_effect=lambda *args: dict(settings(*args), timeout=.5)):
            code, report, _, _ = self.run_fake([call], "trigger", "--follow", "--k", "1", "--only", "TR-02-P1-",
                                               hang=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["success"], [0, 0])
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .0021)
        self.assertEqual(report["trigger"]["cost_estimated_trials"], 1)

    def test_unbillable_pre_output_error_retries_with_unknown_cost(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake(
                [final("temporary error", subtype="error_during_execution", cost=None, error=True)],
                "detection", "--limit", "1", out=out)
            [row] = run.read_jsonl(out / "detection.jsonl")
        self.assertEqual(code, 0)
        self.assertEqual(row["attempts"], 3)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(report["detection"]["cost_estimated_trials"], 0)
        self.assertEqual(report["detection"]["cost_unknown_attempts"], 3)

    def test_limit_results_are_graded_as_abstentions(self):
        for stop in run.LIMIT_STOPS:
            with self.subTest(stop=stop):
                code, report, _, _ = self.run_fake([final(answer(), subtype=stop, error=True)],
                                                   "detection", "--limit", "1")
                self.assertEqual(code, 0)
                self.assertEqual(report["detection"]["missing"], 0)
                self.assertEqual(report["detection"]["abstain"], 1)
                self.assertEqual(report["detection"]["cost_usd"], .01)

    def test_trigger_cutoff_without_a_decision_retains_the_charge(self):
        code, report, _, _ = self.run_fake(
            [final("", subtype="error_max_budget_usd", cost=.05, error=True)], "trigger", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .05)

    def test_trigger_turn_limit_scores_the_observed_trial(self):
        lines = [assistant(f"m{i}") for i in range(run.TRIGGER_WINDOW - 1)]
        lines.append(final("", subtype="error_max_turns", cost=.05, error=True))
        code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1", "--max-turns", "2")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)
        self.assertEqual(report["trigger"]["missing"], 0)
        self.assertEqual(report["trigger"]["cost_usd"], .05)

    def test_trigger_budget_limit_respects_the_scoring_window(self):
        lines = [assistant(f"m{i}") for i in range(run.TRIGGER_WINDOW)]
        lines.append(assistant("next"))
        terminal = final("", subtype="error_max_budget_usd", cost=.01, error=True)
        for options in ((), ("--follow",)):
            with self.subTest(options=options):
                code, report, _, _ = self.run_fake([*lines, terminal], "trigger", "--limit", "1",
                                                   "--max-turns", "6", *options)
                self.assertEqual(code, 0)
                self.assertEqual(report["trigger"]["trials"], 1)
        code, report, _, _ = self.run_fake([lines[0], terminal], "trigger", "--limit", "6", "--workers", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 6)

    def test_follow_budget_cutoff_scores_a_finished_window(self):
        terminal = final("", subtype="error_max_budget_usd", cost=.01, error=True)
        unknown = assistant("a", use("tool", "Skill", skill="unknown:extra"))
        known = assistant("a", use("tool", "Skill", skill="code-security-skills:sca-audit"))
        third_open = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "c", "usage": {}}}})
        fourth = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "d", "usage": {}}}})
        for first, pending in ((unknown, 0), (known, 1)):
            with self.subTest(pending=pending):
                lines = [first, assistant("b"), third_open, assistant("c"), fourth, terminal]
                code, report, _, _ = self.run_fake(lines, "trigger", "--follow", "--limit", "1")
                self.assertEqual(code, 0)
                self.assertEqual(report["trigger"]["trials"], 1)
                self.assertEqual(report["trigger"]["follow_up_incomplete"], pending)
                self.assertEqual(report["trigger"]["play_opened"], [0, pending])
                self.assertEqual(report["trigger"]["cost_usd"], .01)

    def test_budget_cutoff_during_third_turn_does_not_score_an_absent_skill(self):
        third_open = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "c", "usage": {}}}})
        lines = [assistant("a"), assistant("b"), third_open, assistant("c"),
                 final("", subtype="error_max_budget_usd", cost=.01, error=True)]
        code, report, _, _ = self.run_fake(lines, "trigger", "--follow", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .01)

    def test_zero_cost_limit_does_not_retry_with_the_same_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            terminal = final("", subtype="error_max_budget_usd", cost=0, error=True)
            code, report, _, _ = self.run_fake([terminal], "trigger", "--limit", "1", out=out)
            [row] = run.read_jsonl(out / "trigger.jsonl")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(row["attempts"], 1)

    def test_resume_advances_past_an_undecided_per_trial_cutoff(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            terminal = final("", subtype="error_max_budget_usd", cost=.05, error=True)
            args = ("trigger", "--limit", "2", "--workers", "1")
            code, report, _, _ = self.run_fake([assistant("a"), terminal], *args, "--budget-usd", ".1", out=out)
            self.assertEqual(code, 0)
            self.assertEqual(report["trigger"]["missing"], 1)
            code, report, _, _ = self.run_fake([final("")], *args, "--budget-usd", ".2", out=out)
            self.assertEqual(code, 0)
            self.assertEqual(report["trigger"]["missing"], 1)
            self.assertEqual(report["trigger"]["trials"], 1)
            self.assertEqual(len({row["key"] for row in run.read_jsonl(out / "trigger.jsonl")}), 2)

    def test_follow_budget_cutoff_ignores_reads_before_the_skill(self):
        terminal = final("", subtype="error_max_budget_usd", cost=.01, error=True)
        lines = [assistant("a", use("r", "Read", file_path=PLAY)), tool_result("r"),
                 assistant("b", use("s", "Skill", skill="code-security-skills:sca-audit")), terminal]
        code, report, _, _ = self.run_fake(lines, "trigger", "--follow", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)
        self.assertEqual(report["trigger"]["play_opened"], [0, 1])
        self.assertEqual(report["trigger"]["follow_up_incomplete"], 1)

    def test_invalid_assistant_envelope_does_not_complete_the_trigger_window(self):
        invalid = json.dumps({"type": "assistant", "message": {"id": "malformed", "content": None}})
        terminal = final("", subtype="error_max_budget_usd", cost=.01, error=True)
        code, report, _, _ = self.run_fake([invalid, assistant("a"), assistant("b"), terminal],
                                          "trigger", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)

    def test_follow_read_must_be_requested_in_a_later_turn(self):
        read_play = use("r", "Read", file_path=PLAY)
        call_skill = use("s", "Skill", skill="code-security-skills:sca-audit")
        terminal = final("", subtype="error_max_budget_usd", cost=.01, error=True)
        for blocks in ((read_play, call_skill), (call_skill, read_play)):
            with self.subTest(blocks=blocks):
                code, report, _, _ = self.run_fake([assistant("a", *blocks), tool_result("r"), terminal],
                                                   "trigger", "--follow", "--limit", "1")
                self.assertEqual(code, 0)
                self.assertEqual(report["trigger"]["trials"], 1)
                self.assertEqual(report["trigger"]["play_opened"], [0, 1])
                self.assertEqual(report["trigger"]["follow_up_incomplete"], 1)

    def test_buffered_terminal_error_survives_trigger_stop(self):
        terminal = final("fixture execution failed", subtype="error_during_execution", cost=.35, error=True)
        next_turn = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "next", "usage": {}}}})
        lines = [assistant(f"m{i}") for i in range(run.TRIGGER_WINDOW)] + [next_turn, terminal]
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1", out=out)
            [row] = run.read_jsonl(out / "trigger.jsonl")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .35)
        self.assertIn("fixture execution failed", row["error"])

    def test_trigger_stop_preserves_a_terminal_error_split_across_reads(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        terminal = final("fixture failure", subtype="error_during_execution", cost=.35, error=True)
        with mock.patch.object(run, "TRIGGER_SETTLE", 5):
            code, report, _, _ = self.run_fake([call, terminal], "trigger", "--limit", "1", split_result=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .35)

    def test_trigger_stop_preserves_a_terminal_result_written_after_the_qualifying_event(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        terminal = final("fixture failure", subtype="error_during_execution", cost=.35, error=True)
        with mock.patch.object(run, "TRIGGER_SETTLE", 5):
            code, report, _, _ = self.run_fake([call, terminal], "trigger", "--limit", "1", separate_result=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .35)

    def test_unknown_tool_name_prevents_scoring_absence_at_turn_four(self):
        for name in (None, 12, " "):
            with self.subTest(name=name):
                tool = use("unknown", name)
                lines = [assistant("a", tool), assistant("b"), assistant("c"), assistant("d"),
                         final("", subtype="error_max_budget_usd", error=True)]
                code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1")
                self.assertEqual(code, 0)
                self.assertEqual(report["trigger"]["missing"], 1)

    def test_zero_charge_terminal_output_prevents_pre_output_retry(self):
        terminal = json.dumps({"type": "result", "is_error": True,
                               "subtype": "error_during_execution", "total_cost_usd": 0,
                               "usage": {"output_tokens": 100}})
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake([terminal], "detection", "--limit", "1", out=out)
            [row] = run.read_jsonl(out / "detection.jsonl")
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["cost_usd"], 0)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(row["attempts"], 1)

    def test_unloaded_skill_namespace_does_not_score_a_budget_cutoff(self):
        call = assistant("a", use("skill", "Skill", skill="unloaded:sca-audit"))
        terminal = final("", subtype="error_max_budget_usd", cost=.35, error=True)
        code, report, _, _ = self.run_fake([call, terminal], "trigger", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .35)

    def test_invalid_skill_identity_prevents_an_absence_or_a_later_first_call(self):
        malformed = {"type": "tool_use", "id": "bad", "name": "Skill", "input": []}
        known = use("skill", "Skill", skill="code-security-skills:sca-audit")
        for blocks in ([malformed], [malformed, known]):
            with self.subTest(blocks=blocks):
                lines = [assistant("a", *blocks), assistant("b"), assistant("c"), assistant("d"),
                         final("", subtype="error_max_budget_usd", error=True)]
                code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1")
                self.assertEqual(code, 0)
                self.assertEqual(report["trigger"]["missing"], 1)

    def test_confirmed_cap_is_not_a_fatal_provider_error(self):
        terminal = json.dumps({"type": "result", "is_error": True, "subtype": "error_max_budget_usd",
                               "errors": ["Per-trial usage limit reached"], "total_cost_usd": .35})
        code, report, _, _ = self.run_fake([terminal], "trigger", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)

    def test_corrupt_protocol_record_prevents_scoring_trigger_absence(self):
        lines = [assistant("a"), assistant("b"), '{"type":', assistant("b"), assistant("c"), assistant("d"),
                 final("", subtype="error_max_budget_usd", error=True)]
        code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)

    def test_malformed_protocol_line_marks_estimated_spend_incomplete(self):
        for line, expected in (('{"type":', 1), ("launcher status", 0)):
            with self.subTest(line=line):
                code, report, _, _ = self.run_fake([assistant("a"), line], "detection", "--limit", "1")
                self.assertEqual(code, 0)
                self.assertEqual(report["detection"]["cost_usd"], .0021)
                self.assertEqual(report["detection"]["cost_unknown_attempts"], expected)

    def test_a_nonzero_launcher_exit_is_not_an_intentional_trigger_stop(self):
        lines = [assistant(f"m{i}") for i in range(run.TRIGGER_WINDOW + 1)]
        code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1", exit_code=3)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)

    def test_timeout_gives_the_launcher_time_to_report_final_cost(self):
        terminal = final(answer(), cost=.35)
        settings = run.settings
        with mock.patch.object(run, "settings", side_effect=lambda kind, args:
                               {**settings(kind, args), "timeout": .6}):
            code, report, _, _ = self.run_fake([], "detection", "--limit", "1", terminal_on_term=terminal)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["cost_usd"], .35)
        self.assertEqual(report["detection"]["missing"], 1)

    def test_complete_unterminated_result_is_seen_before_launcher_timeout(self):
        settings = run.settings
        with mock.patch.object(run, "settings", side_effect=lambda kind, args:
                               {**settings(kind, args), "timeout": 1}):
            code, report, _, _ = self.run_fake([final(answer(), cost=.35)], "detection", "--limit", "1",
                                               final_newline=False, finish_delay=1.5)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_invalid_suffix_discards_an_unterminated_candidate_result(self):
        code, report, _, _ = self.run_fake(
            [final(answer(), cost=.35), "ignored invalid suffix"],
            "detection", "--limit", "1", separate_result=True, join_result_parts=True,
        )
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(report["detection"]["cost_usd"], 0)

    def test_result_read_before_deadline_scores_even_when_parsing_finishes_late(self):
        settings = run.settings
        feed = run.Transcript.feed

        def slow_feed(stream, line):
            time.sleep(.5)
            return feed(stream, line)

        with (mock.patch.object(run, "settings", side_effect=lambda kind, args:
                                {**settings(kind, args), "timeout": .35}),
              mock.patch.object(run.Transcript, "feed", slow_feed)):
            code, report, _, _ = self.run_fake([final(answer(), cost=.35)], "detection", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_trigger_record_read_before_deadline_scores_after_slow_parsing(self):
        settings = run.settings
        feed = run.Transcript.feed
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))

        def slow_feed(stream, line):
            time.sleep(.5)
            return feed(stream, line)

        with (mock.patch.object(run, "settings", side_effect=lambda kind, args:
                                {**settings(kind, args), "timeout": .35}),
              mock.patch.object(run.Transcript, "feed", slow_feed)):
            code, report, _, _ = self.run_fake([call], "trigger", "--limit", "1", hang=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)

    def test_queued_result_is_on_time_when_the_watchdog_observes_launcher_exit(self):
        settings = run.settings
        feed = run.Transcript.feed

        def delay_first_record(stream, line):
            if json.loads(line).get("type") == "assistant":
                time.sleep(.7)
            return feed(stream, line)

        with (mock.patch.object(run, "settings", side_effect=lambda kind, args:
                                {**settings(kind, args), "timeout": .45}),
              mock.patch.object(run.Transcript, "feed", delay_first_record)):
            code, report, _, _ = self.run_fake([assistant("a"), final(answer(), cost=.35)],
                                               "detection", "--limit", "1", separate_result=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_ready_eof_commits_final_record_after_drain_deadline(self):
        settings = run.settings
        feed = run.Transcript.feed

        def delay_first_record(stream, line):
            if json.loads(line).get("type") == "assistant":
                time.sleep(.7)
            return feed(stream, line)

        with (mock.patch.object(run, "settings", side_effect=lambda kind, args:
                                {**settings(kind, args), "timeout": .45}),
              mock.patch.object(run, "SHUTDOWN_GRACE", .1),
              mock.patch.object(run.Transcript, "feed", delay_first_record)):
            code, report, _, _ = self.run_fake([assistant("a"), final(answer(), cost=.35)],
                                               "detection", "--limit", "1", final_newline=False)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_late_watchdog_probe_does_not_make_a_late_result_on_time(self):
        settings = run.settings
        timer_run = run.threading.Timer.run

        def delay_watchdog(timer):
            time.sleep(.5)
            timer_run(timer)

        with (mock.patch.object(run, "settings", side_effect=lambda kind, args:
                                {**settings(kind, args), "timeout": .15}),
              mock.patch.object(run.threading.Timer, "run", delay_watchdog)):
            code, report, _, _ = self.run_fake([final(answer(), cost=.35)], "detection",
                                               "--limit", "1", emit_delay=.3)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_late_terminal_result_is_only_billed_when_the_timer_did_not_run(self):
        settings = run.settings
        with (mock.patch.object(run, "settings", side_effect=lambda kind, args:
                                {**settings(kind, args), "timeout": .1}),
              mock.patch.object(run.threading.Timer, "start"),
              mock.patch.object(run.threading.Timer, "join")):
            code, report, _, _ = self.run_fake([final("The application enforces a usage limit.", cost=.35)], "detection",
                                               "--limit", "1", emit_delay=.25)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_trigger_waits_for_natural_failure_during_stdout_cleanup(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        code, report, _, _ = self.run_fake([call], "trigger", "--limit", "1",
                                           cleanup=True, cleanup_delay=.06, exit_code=3)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)

    def test_intentional_stop_preserves_trigger_score_with_a_truncated_tail(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        code, report, _, _ = self.run_fake([call, '{"type":"stream_event"'],
                                           "trigger", "--limit", "1", hang=True, final_newline=False)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)
        self.assertEqual(report["trigger"]["cost_unknown_attempts"], 1)

    def test_truncated_final_record_at_eof_leaves_spend_incomplete(self):
        code, report, _, _ = self.run_fake([assistant("a"), '{"type":"result"'],
                                           "detection", "--limit", "1", final_newline=False)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .0021)
        self.assertEqual(report["detection"]["cost_unknown_attempts"], 1)

    def test_delayed_delimiter_confirms_an_on_time_result(self):
        settings = run.settings
        with mock.patch.object(run, "settings", side_effect=lambda kind, args:
                               {**settings(kind, args), "timeout": .4}):
            code, report, _, _ = self.run_fake([final(answer(), cost=.35)], "detection", "--limit", "1",
                                               final_newline=False, terminal_on_term=" ")
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_unterminated_status_after_result_does_not_discard_the_score(self):
        code, report, _, _ = self.run_fake([final(answer(), cost=.35), "status"], "detection",
                                           "--limit", "1", hold_stdout=True, final_newline=False)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .35)

    def test_stalled_launcher_does_not_commit_an_unterminated_result(self):
        settings = run.settings
        terminal = final(answer(), cost=.35)
        with (mock.patch.object(run, "SHUTDOWN_GRACE", .3),
              mock.patch.object(run, "settings", side_effect=lambda kind, args:
                                {**settings(kind, args), "timeout": .25})):
            code, report, _, _ = self.run_fake([terminal], "detection", "--limit", "1",
                                               final_newline=False, terminal_on_term=terminal)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(report["detection"]["cost_usd"], 0)

    def test_terminal_result_after_intentional_stop_keeps_trigger_score(self):
        settings = run.settings
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        with mock.patch.object(run, "settings", side_effect=lambda kind, args:
                               {**settings(kind, args), "timeout": .6}):
            code, report, _, _ = self.run_fake([call], "trigger", "--limit", "1",
                                               terminal_on_term=final(answer(), cost=.35))
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .35)

    def test_terminal_trigger_record_does_not_prevent_timeout_cleanup(self):
        settings = run.settings
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(
                run, "settings", side_effect=lambda kind, args: {**settings(kind, args), "timeout": .6}):
            out = Path(folder)
            code, report, _, _ = self.run_fake([call, final(answer())], "trigger", "--limit", "1",
                                               cleanup_on_term=True, out=out)
            [diagnostics] = list((out / "transcripts").glob("*.err"))
            self.assertIn("launcher cleanup completed", diagnostics.read_text())
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)

    def test_late_cli_budget_cutoff_does_not_block_resume_after_timeout(self):
        terminal = json.dumps({"type": "result", "subtype": "error_max_budget_usd", "is_error": True,
                               "errors": ["Per-trial usage limit reached"], "total_cost_usd": .35})
        settings = run.settings
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(
                run, "settings", side_effect=lambda kind, args: {**settings(kind, args), "timeout": .6}):
            out = Path(folder)
            args = ("detection", "--limit", "1")
            code, report, _, _ = self.run_fake([], *args, terminal_on_term=terminal, out=out)
            self.assertEqual(code, 0)
            self.assertEqual(report["detection"]["missing"], 1)
            [row] = run.read_jsonl(out / "detection.jsonl")
            self.assertTrue(row["timed_out"])
            self.assertEqual(row["stop"], "error_max_budget_usd")
            code, report, _, _ = self.run_fake([final(answer())], *args, out=out)
            self.assertEqual(code, 0)
            self.assertEqual(report["detection"]["trials"], 1)
            self.assertEqual(report["detection"]["cost_usd"], .36)

    def test_pre_output_timeout_with_a_late_zero_cost_limit_is_retried(self):
        stream = read([final("", subtype="error_max_budget_usd", cost=0, error=True)])
        stream.timed_out = True
        trial = {"key": "fixture", "unit": "fixture", "k": 0}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(
                run, "attempt", return_value=(stream, False, "")) as attempt:
            args = argparse.Namespace(retry_wait=0)
            row = run.run_trial(trial, {"kind": "detection"}, args, PLUGINS, {}, Path(folder))
        self.assertTrue(row["missing"])
        self.assertFalse(row["capped"])
        self.assertEqual(attempt.call_count, 3)

    def test_stopping_at_the_next_turn_records_unfinished_usage(self):
        next_turn = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "next", "usage": {"input_tokens": 1000}}}})
        lines = [assistant("a"), assistant("b"), assistant("c"), next_turn]
        code, report, _, _ = self.run_fake(lines, "trigger", "--follow", "--limit", "1", hang=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)
        self.assertEqual(report["trigger"]["cost_estimated_trials"], 1)
        self.assertEqual(report["trigger"]["cost_unknown_attempts"], 1)

    def test_partial_streams_preserve_usage_and_report_incomplete_cost(self):
        terminal = json.dumps({"type": "result", "subtype": "error_during_execution", "is_error": True})
        for ident in (None, "a"):
            with self.subTest(ident=ident), tempfile.TemporaryDirectory() as folder:
                out = Path(folder)
                start = json.dumps({"type": "stream_event", "event": {
                    "type": "message_start", "message": {"id": ident, "usage": {"input_tokens": 1000}}}})
                delta = json.dumps({"type": "stream_event", "event": {"type": "message_delta"}})
                code, report, _, _ = self.run_fake([start, delta, terminal], "detection", "--limit", "1", out=out)
                [row] = run.read_jsonl(out / "detection.jsonl")
                self.assertEqual(code, 0)
                self.assertEqual(report["detection"]["cost_usd"], .002)
                self.assertEqual(report["detection"]["cost_unknown_attempts"], 1)
                self.assertEqual(row["attempts"], 1)

    def test_an_unidentified_assistant_record_preserves_usage_and_is_not_retried(self):
        terminal = json.dumps({"type": "result", "subtype": "error_during_execution", "is_error": True})
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake([assistant(None), terminal], "detection", "--limit", "1", out=out)
            [row] = run.read_jsonl(out / "detection.jsonl")
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["cost_usd"], .0021)
        self.assertEqual(row["attempts"], 1)

    def test_malformed_earlier_turn_prevents_absence_or_first_call_scoring(self):
        malformed = json.dumps({"type": "assistant", "message": {"id": "a", "content": None}})
        call = assistant("b", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        for lines in ([malformed, final("")],
                      [malformed, call, final("", subtype="error_max_budget_usd", error=True)]):
            with self.subTest(lines=lines):
                code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1")
                self.assertEqual(code, 0)
                self.assertEqual(report["trigger"]["missing"], 1)

    def test_unidentified_first_turn_does_not_promote_a_fourth_turn_skill(self):
        lines = [assistant(None), assistant("b"), assistant("c"),
                 assistant("d", use("skill", "Skill", skill="code-security-skills:sca-audit")),
                 final("", subtype="error_max_turns", cost=.35, error=True)]
        code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["missing"], 1)
        self.assertEqual(report["trigger"]["cost_usd"], .35)

    def test_trigger_stop_bounds_stdout_drain_when_a_descendant_holds_the_pipe(self):
        terminal = final("fixture execution failed", subtype="error_during_execution", cost=.35, error=True)
        lines = [assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit")), terminal]
        for final_newline in (True, False):
            with self.subTest(final_newline=final_newline):
                started = time.monotonic()
                code, report, _, _ = self.run_fake(lines, "trigger", "--limit", "1",
                                                   hold_stdout=True, final_newline=final_newline)
                self.assertLess(time.monotonic() - started, 4)
                self.assertEqual(code, 0)
                self.assertEqual(report["trigger"]["missing"], 1)
                self.assertEqual(report["trigger"]["cost_usd"], .35 if final_newline else .0021)

    def test_terminal_result_allows_cleanup_after_stdout_closes(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake([final(answer())], "detection", "--limit", "1",
                                               cleanup=True, out=out)
            [diagnostics] = list((out / "transcripts").glob("*.err"))
            self.assertIn("launcher cleanup completed", diagnostics.read_text())
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 1)

    def test_intentional_trigger_stop_allows_launcher_cleanup(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake([call], "trigger", "--limit", "1",
                                               cleanup_on_term=True, exit_code=1, out=out)
            [diagnostics] = list((out / "transcripts").glob("*.err"))
            self.assertIn("launcher cleanup completed", diagnostics.read_text())
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)

    def test_buffered_unterminated_trigger_result_allows_launcher_cleanup(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake([call, final(answer())], "trigger", "--limit", "1",
                                               cleanup=True, final_newline=False, out=out)
            [diagnostics] = list((out / "transcripts").glob("*.err"))
            self.assertIn("launcher cleanup completed", diagnostics.read_text())
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)

    def test_unterminated_result_is_not_committed_when_a_descendant_holds_stdout(self):
        started = time.monotonic()
        code, report, _, _ = self.run_fake([final(answer(), cost=.35)], "detection", "--limit", "1",
                                           hold_stdout=True, final_newline=False)
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["cost_usd"], 0)
        self.assertEqual(report["detection"]["missing"], 1)

    def test_launcher_exit_reaps_helpers_and_commits_the_final_record(self):
        for final_newline in (True, False):
            with (self.subTest(final_newline=final_newline),
                  mock.patch.object(run.os, "killpg", wraps=run.os.killpg) as killpg):
                code, report, _, _ = self.run_fake([final(answer(), cost=.35)], "detection", "--limit", "1",
                                                   hold_stdout=True, detached=False, final_newline=final_newline)
            self.assertEqual(code, 0)
            self.assertEqual(report["detection"]["trials"], 1)
            self.assertEqual(report["detection"]["cost_usd"], .35)
            self.assertTrue(any(call.args[1] == signal.SIGKILL for call in killpg.call_args_list))

    def test_a_qualifying_call_latches_stop_even_when_next_turn_shares_read(self):
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        next_turn = json.dumps({"type": "stream_event", "event": {
            "type": "message_start", "message": {"id": "b", "usage": {}}}})
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            self.run_fake([call, next_turn], "trigger", "--limit", "1", hang=True, out=out)
            [row] = run.read_jsonl(out / "trigger.jsonl")
        self.assertTrue(row["stopped"])
        self.assertFalse(row["missing"])

    def test_a_last_assistant_line_can_score_without_a_newline(self):
        line = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        code, report, _, _ = self.run_fake([line], "trigger", "--limit", "1", final_newline=False)
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)

    def test_on_time_unterminated_assistant_scores_after_a_delayed_delimiter(self):
        settings = run.settings
        call = assistant("a", use("skill", "Skill", skill="code-security-skills:sca-audit"))
        with mock.patch.object(run, "settings", side_effect=lambda kind, args:
                               {**settings(kind, args), "timeout": .4}):
            code, report, _, _ = self.run_fake([call], "trigger", "--limit", "1",
                                               final_newline=False, terminal_on_term=" ")
        self.assertEqual(code, 0)
        self.assertEqual(report["trigger"]["trials"], 1)

    def test_turn_limit_with_missing_assistant_content_is_unscored_on_resume(self):
        malformed = json.dumps({"type": "assistant", "message": {"id": "lost", "content": None}})
        terminal = final("", subtype="error_max_turns", cost=.01, error=True)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            code, report, _, _ = self.run_fake([malformed, assistant("second"), assistant("third"), terminal],
                                               "trigger", "--limit", "1", out=out)
            self.assertEqual(code, 0)
            self.assertEqual(report["trigger"]["missing"], 1)
            code, report, _, _ = self.run_fake([assistant("a"), assistant("b"), assistant("c"), terminal],
                                               "trigger", "--limit", "1", out=out)
            self.assertEqual(code, 0)
            self.assertEqual(report["trigger"]["missing"], 1)
            [row] = run.read_jsonl(out / "trigger.jsonl")
            self.assertTrue(row["capped"])

    def test_malformed_result_subtype_retains_the_charge(self):
        code, report, _, _ = self.run_fake([final("", subtype=[], cost=.05, error=True)], "detection", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["missing"], 1)
        self.assertEqual(report["detection"]["cost_usd"], .05)

    def test_budget_stops_cleanly(self):
        code, report, out, _ = self.run_fake([final(answer(), cost=0.6)], "detection", "--budget-usd", "1.3",
                                             "--workers", "3")
        self.assertEqual(code, 0)
        self.assertEqual(report["detection"]["trials"], 2)
        self.assertIn("2 of 48 trials scored; the budget of USD 1.3 ran out", out)

    def test_an_api_error_is_the_runners_error(self):
        terminal = json.dumps({"type": "result", "errors": ["Invalid API key"], "is_error": True})
        code, report, _, err = self.run_fake([terminal], "detection", "--workers", "1")
        self.assertEqual(code, 1)
        self.assertEqual(report["meta"]["detection"]["missing"], 1)
        self.assertIn("Invalid API key", err)

    def test_comparison_with_the_baseline(self):
        code, _, out, _ = self.run_fake([final(answer())], "detection", "--k", "1", "--limit", "1",
                                        "--baseline", str(EVALS / "results" / "baseline.json"))
        self.assertEqual(code, 0)
        self.assertIn("| Metric | This run | Baseline |", out)


if __name__ == "__main__":
    unittest.main()
