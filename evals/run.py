#!/usr/bin/env python3
"""Trigger and detection evals for the two plugins. See evals/README.md.

    run.py [trigger|detection|invoked|report] [options]

Without a subcommand: trigger, then detection, then the report, within one budget.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import hashlib
import itertools
import json
import os
import random
import re
import select
import selectors
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

EVALS = Path(__file__).resolve().parent
PROMPTS = EVALS / "trigger" / "prompts.jsonl"
PROJECTS = EVALS / "trigger" / "projects"
DETECTION = EVALS / "detection"
TOOLS = "Skill,Read,Grep,Glob"
TRIGGER_WINDOW = 3  # a Skill call after this turn does not count
DETECTION_ALLOWANCE = 0.06  # USD per detection trial held back from trigger when both run
INVOKED_SKILL = {
    "web/API": "code-security-skills:code-review-security",
    "IaC": "code-security-skills:iac-security-review",
    "MCP server": "ai-security-skills:mcp-server-review",
    "agentic/LLM app": "ai-security-skills:llm-risk-assess",
}
# USD per million tokens (claude-sonnet-5-5), used when the CLI gives no cost.
PRICES = {"input_tokens": 2.0, "output_tokens": 10.0, "cache_read_input_tokens": 0.1,
          "ephemeral_5m_input_tokens": 2.5, "ephemeral_1h_input_tokens": 4.0}
PASSED_ENV = ("ANTHROPIC_BASE_URL", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY",
              "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE")
FATAL = ("invalid api key", "authentication_error", "please run /login", "oauth token",
         "credit balance", "usage limit")
ACCOUNTING_VERSION = 2
TRIGGER_SETTLE = .15
SHUTDOWN_GRACE = 10
WAITID_SUPPORTED = hasattr(os, "waitid") and hasattr(os, "WNOWAIT")
KQUEUE_SUPPORTED = hasattr(select, "kqueue")
LIMIT_STOPS = {"error_max_turns", "error_max_budget_usd"}


class RunnerError(Exception):
    pass


def read_jsonl(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass  # a line cut off by an interrupted run
    return rows


def load_cases():
    return {c["id"]: c for c in read_jsonl(DETECTION / "cases.jsonl")}


def load_queries():
    return {q["id"]: q for q in read_jsonl(PROMPTS)}


def plugin_dirs(root):
    found = sorted(p for p in Path(root).resolve().glob("*") if (p / ".claude-plugin" / "plugin.json").is_file())
    if not found:
        raise RunnerError(f"no plugin with .claude-plugin/plugin.json under {root}")
    return found


def skill_names(plugins):
    return sorted({p.parent.name for d in plugins for p in d.glob("skills/*/SKILL.md")})


def qualified_skill_names(plugins):
    names = []
    for plugin in plugins:
        manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        names.extend(f"{manifest['name']}:{path.parent.name}" for path in plugin.glob("skills/*/SKILL.md"))
    return sorted(names)


def tree_hash(*roots):
    digest = hashlib.sha256()
    for root in roots:
        for path in sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            digest.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()[:16]


# ---------------------------------------------------------------- transcript

def scored_trigger_skill(calls, skills, qualified=None):
    for call in calls:
        if call["turn"] > TRIGGER_WINDOW:
            continue
        name = call["skill"].split(":")[-1]
        if name in skills and (qualified is None or call["skill"] == name or call["skill"] in qualified):
            return name
    return None


def object_fields(value):
    return value if isinstance(value, dict) else {}

CACHE_DURATIONS = ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens")
CACHE_TOTAL = "cache_creation_input_tokens"


def valid_count(value):
    return type(value) in (int, float) and 0 <= value < float("inf")


def usage_counters(value):
    usage = object_fields(value)
    counters = {key: usage[key] for key in (*PRICES, CACHE_TOTAL) if valid_count(usage.get(key))}
    written = object_fields(usage.get("cache_creation"))
    for key in CACHE_DURATIONS:
        if valid_count(written.get(key)):
            counters[key] = max(counters.get(key, 0), written[key])
    return counters


def merge_usage(previous, incoming):
    return {key: max(previous.get(key, 0), incoming.get(key, 0))
            for key in previous.keys() | incoming.keys()}


class Transcript:
    """Incremental reader of `claude -p --output-format stream-json --verbose`."""

    def __init__(self, skill_catalog=None):
        self._skill_catalog = skill_catalog
        self.usage = {}  # message id -> usage, in turn order
        self.completed_turns = set()
        self.malformed_turns = set()
        self.unknown_turn = None
        self.unidentified_usage = None
        self.unmatched_replies = 0
        self.active_final_output = False
        self.active_stream_stopped = False
        self.unidentified_streams = []
        self.anonymous_usage = None
        self.anonymous_first_unknown = False
        self.anonymous_had_assistant = False
        self.active_stream_id = None
        self.active_stream_matched = False
        self.latest_started_turn = 0
        self.unidentified_open = False
        self.incomplete_usage_ids = set()
        self.incomplete_unidentified_usage = False
        self.incomplete_anonymous_usage = False
        self.tools = []
        self.ok = set()
        self.result = None
        self.timed_out = False
        self.truncated_record = False
        self.malformed_protocol = False
        self.open = None  # id of the message whose final token count has not arrived

    def note_unfinished_stream(self):
        if not self.active_final_output:
            if self.open:
                self.incomplete_usage_ids.add(self.open)
            elif self.unidentified_open:
                self.incomplete_anonymous_usage = True

    def close_stream(self, final_output=False):
        self.active_stream_stopped = True
        if final_output:
            self.active_final_output = True
            self.incomplete_usage_ids.discard(self.active_stream_id)
            self.incomplete_anonymous_usage = False
        else:
            self.note_unfinished_stream()
        self.open = None
        self.unidentified_open = False

    def note_malformed_protocol(self):
        self.malformed_protocol = True
        self.note_evidence_gap(max(1, len(self.usage), self.latest_started_turn))

    def note_evidence_gap(self, turn):
        self.malformed_turns.add(turn)
        self.tools.append({"id": None, "name": None, "input": {}, "turn": turn})

    def feed(self, line):
        try:
            event = json.loads(line)
        except ValueError:
            return False
        if not isinstance(event, dict):
            return False
        kind, message = event.get("type"), object_fields(event.get("message"))
        if kind == "stream_event":
            part = object_fields(event.get("event"))
            if part.get("type") == "message_start":
                start = object_fields(part.get("message"))
                ident = start.get("id")
                usage = usage_counters(start.get("usage"))
                self.note_unfinished_stream()
                self.active_final_output = False
                self.active_stream_stopped = False
                if self.anonymous_usage is not None:
                    self.unidentified_streams.append(self.anonymous_usage)
                    self.incomplete_unidentified_usage |= self.incomplete_anonymous_usage
                    self.incomplete_anonymous_usage = False
                    self.anonymous_usage = None
                self.active_stream_matched = False
                self.unidentified_open = not isinstance(ident, str) or not ident
                if self.unidentified_open:
                    self.active_stream_id = self.open = None
                    self.anonymous_first_unknown = self.unknown_turn is None
                    self.anonymous_had_assistant = False
                    self.latest_started_turn = max(self.latest_started_turn, len(self.usage) + 1)
                    if self.anonymous_first_unknown:
                        self.unknown_turn = len(self.usage) + 1
                    self.anonymous_usage = usage
                else:
                    self.active_stream_id = self.open = ident
                    self.usage[ident] = merge_usage(self.usage.get(ident, {}), usage)
                    self.latest_started_turn = max(self.latest_started_turn, list(self.usage).index(ident) + 1)
            elif part.get("type") == "message_delta":
                usage = usage_counters(part.get("usage"))
                if self.active_stream_id:
                    ident = self.active_stream_id
                    self.usage[ident] = merge_usage(self.usage[ident], usage)
                elif self.anonymous_usage is not None:
                    self.anonymous_usage = merge_usage(self.anonymous_usage, usage)
                stop_reason = object_fields(part.get("delta")).get("stop_reason")
                if isinstance(stop_reason, str) and stop_reason:
                    self.close_stream(final_output="output_tokens" in usage)
            elif part.get("type") == "message_stop":
                self.close_stream()
        elif kind == "assistant":
            ident = message.get("id")
            usage = usage_counters(message.get("usage"))
            if not isinstance(ident, str) or not ident:
                active = self.active_stream_id if self.open or not self.active_stream_matched else None
                if self.unknown_turn is None:
                    self.unknown_turn = list(self.usage).index(active) + 1 if active else len(self.usage) + 1
                if active:
                    self.usage[active] = merge_usage(self.usage[active], usage)
                    self.active_stream_matched = True
                    reported_final = self.active_stream_stopped and "output_tokens" in usage
                    self.active_final_output |= reported_final
                    if reported_final:
                        self.incomplete_usage_ids.discard(active)
                elif self.anonymous_usage is not None:
                    self.anonymous_usage = merge_usage(self.anonymous_usage, usage)
                    if self.active_stream_stopped and self.active_stream_matched:
                        self.incomplete_unidentified_usage = True
                    self.active_stream_matched |= self.active_stream_stopped
                    self.anonymous_had_assistant = True
                    reported_final = self.active_stream_stopped and "output_tokens" in usage
                    self.active_final_output |= reported_final
                    if reported_final:
                        self.incomplete_anonymous_usage = False
                else:
                    self.unmatched_replies += 1
                    self.unidentified_usage = merge_usage(self.unidentified_usage or {}, usage)
                return True
            recover_anonymous = (self.anonymous_usage is not None and not self.active_stream_matched
                                 and ident not in self.usage)
            associated = ident == self.active_stream_id or recover_anonymous
            final_output = "output_tokens" in usage and (not associated or self.active_stream_stopped)
            if recover_anonymous:
                usage = merge_usage(self.anonymous_usage, usage)
                self.active_stream_id = ident
                self.open = ident if self.unidentified_open else None
                if self.incomplete_anonymous_usage and not final_output:
                    self.incomplete_usage_ids.add(ident)
                self.incomplete_anonymous_usage = False
                self.anonymous_usage = None
                self.unidentified_open = False
                if self.anonymous_first_unknown and not self.anonymous_had_assistant:
                    self.unknown_turn = None
            self.usage[ident] = merge_usage(self.usage.get(ident, {}), usage)
            if final_output:
                self.incomplete_usage_ids.discard(ident)
            if ident == self.active_stream_id:
                self.active_stream_matched = True
                self.active_final_output |= final_output
            turn = list(self.usage).index(ident) + 1
            content = message.get("content")
            if not isinstance(content, list):
                self.note_evidence_gap(turn)
                return True
            self.completed_turns.add(turn)
            if any(not isinstance(block, (str, dict)) for block in content):
                self.malformed_turns.add(turn)
            for block in content:
                if not isinstance(block, dict):
                    continue
                block_type = block.get("type")
                if not isinstance(block_type, str) or not block_type.strip():
                    self.note_evidence_gap(turn)
                    continue
                if block_type == "tool_use":
                    tool_id = block.get("id")
                    name = block.get("name")
                    if not isinstance(name, str) or not name.strip():
                        self.note_evidence_gap(turn)
                        continue
                    if not isinstance(tool_id, str) or not tool_id:
                        if name != "Skill":
                            continue
                        tool_id = None
                    arguments = object_fields(block.get("input"))
                    if name == "Skill":
                        skill = arguments.get("skill")
                        if not isinstance(skill, str) or not skill.strip():
                            arguments = {}
                            self.malformed_turns.add(turn)
                    self.tools.append({"id": tool_id, "name": name, "input": arguments, "turn": turn})
        elif kind == "user" and isinstance(message.get("content"), list):
            for block in message["content"]:
                if isinstance(block, dict) and block.get("type") == "tool_result" and not block.get("is_error"):
                    tool_id = block.get("tool_use_id")
                    if isinstance(tool_id, str) and tool_id:
                        self.ok.add(tool_id)
        elif kind == "result" and self.result is None:
            self.result = event
        return True

    def skill_calls(self):
        return [{"skill": str(t["input"].get("skill", "")), "turn": t["turn"]}
                for t in self.tools if t["name"] == "Skill"]

    def skill_catalog(self, plugins):
        if self._skill_catalog is None:
            self._skill_catalog = (frozenset(skill_names(plugins)), frozenset(qualified_skill_names(plugins)))
        return self._skill_catalog

    def trigger_skill(self, plugins):
        # A typed Skill record can establish its own identity among unrelated
        # malformed blocks. An unreadable Skill record can hide an earlier call.
        calls = []
        for tool in self.tools:
            turn = tool["turn"]
            if turn > TRIGGER_WINDOW:
                continue
            if tool["name"] is None:
                break
            if tool["name"] != "Skill":
                continue
            skill = tool["input"].get("skill", "")
            if not skill or not self.trigger_window_complete(turn - 1):
                break
            if self.unknown_turn is not None and turn >= self.unknown_turn:
                break
            calls.append({"skill": skill, "turn": turn})
        return scored_trigger_skill(calls, *self.skill_catalog(plugins)) if calls else None

    def opened(self, plugins, after_skill=None):
        """Return successful plugin reads, optionally after the scored skill call."""
        found = []
        after_turn = 0
        qualified = self.skill_catalog(plugins)[1] if after_skill is not None else ()
        for tool in self.tools:
            if after_skill is not None:
                call = {"skill": tool["input"].get("skill", ""), "turn": tool["turn"]}
                if tool["name"] == "Skill" and scored_trigger_skill([call], [after_skill], qualified):
                    after_turn = tool["turn"]
                    after_skill = None
                continue
            if tool["turn"] <= after_turn or tool["name"] != "Read" or tool["id"] not in self.ok:
                continue
            path = str(tool["input"].get("file_path", ""))
            for plugin in plugins:
                if path.startswith(str(plugin) + os.sep):
                    rel = os.path.relpath(path, plugin)
                    if {"plays", "references"} & set(Path(rel).parts[:-1]):
                        found.append(f"{plugin.name}/{rel}")
        return found

    def trigger_window_complete(self, turn_limit=TRIGGER_WINDOW):
        last_turn = min(turn_limit, TRIGGER_WINDOW)
        return (self.unknown_turn is None or self.unknown_turn > last_turn) and all(
            turn in self.completed_turns and turn not in self.malformed_turns
            for turn in range(1, last_turn + 1))

    def trigger_window_closed(self):
        # The next turn proves that all assistant records for the window arrived.
        return (max(len(self.usage), self.latest_started_turn) > TRIGGER_WINDOW
                and self.trigger_window_complete())

    def should_stop(self, follow, plugins):
        """Whether a trigger trial has shown everything it is scored on."""
        call = self.trigger_skill(plugins)
        if call is None:
            return self.trigger_window_closed()
        if self.open or self.unidentified_open:
            return False  # let the message finish, so that its cost is known
        return not follow or bool(self.opened(plugins, after_skill=call))

    def usage_incomplete(self):
        terminal = usage_counters((self.result or {}).get("usage"))
        required = {"input_tokens", "output_tokens"}
        if (self.truncated_record or self.malformed_protocol or self.open is not None
                or self.unidentified_open or self.incomplete_usage_ids
                or self.incomplete_unidentified_usage or self.incomplete_anonymous_usage):
            return True
        if required <= terminal.keys():
            return False
        usage = [*self.usage.values(), *self.unidentified_streams]
        usage.extend(counters for counters in (self.anonymous_usage, self.unidentified_usage)
                     if counters is not None)
        return self.unmatched_replies > 1 or not usage or any(not required <= counters.keys() for counters in usage)

    def cost(self):
        """(USD or None, estimated). Prefer the CLI's cost, then price its usage."""
        def counters(usage):
            values = usage_counters(usage)
            known_writes = sum(values.get(key, 0) for key in CACHE_DURATIONS)
            if CACHE_TOTAL in values or any(key in values for key in CACHE_DURATIONS):
                values[CACHE_TOTAL] = max(values.get(CACHE_TOTAL, 0), known_writes)
            return values

        result = self.result or {}
        if valid_count(result.get("total_cost_usd")):
            return result["total_cost_usd"], False
        streamed = collections.Counter(counters(self.unidentified_usage))
        for usage in [*self.usage.values(), *self.unidentified_streams, self.anonymous_usage]:
            streamed.update(counters(usage))
        terminal = counters(result.get("usage"))
        # These sources overlap, but either can omit counters. Reconcile each
        # category before pricing cache tokens with an unknown duration.
        merged = {key: max(streamed[key], terminal.get(key, 0)) for key in streamed.keys() | terminal.keys()}
        if merged:
            known_writes = sum(merged.get(key, 0) for key in CACHE_DURATIONS)
            remaining = max(0, merged.get(CACHE_TOTAL, 0) - known_writes)
            priced = sum(merged.get(key, 0) * price for key, price in PRICES.items())
            return (priced + remaining * PRICES["ephemeral_5m_input_tokens"]) / 1e6, True
        return None, False


# ---------------------------------------------------------------- running

def trials(kind, args):
    out = []
    if kind == "trigger":
        for q in load_queries().values():
            for k in range(args.k):
                out.append({"key": f"{q['id']}-{k}", "unit": q["id"], "k": k,
                            "source": PROJECTS / q["project"], "prompt": q["query"]})
    else:
        prompt = (DETECTION / "prompt.txt").read_text(encoding="utf-8").strip()
        for c in load_cases().values():
            for k in range(args.k):
                named = INVOKED_SKILL[c["domain"]] if kind == "invoked" else None
                text = f"Use the {named} skill for this task.\n\n{prompt}" if named else prompt
                out.append({"key": f"{c['id']}-{k}", "unit": c["id"], "k": k, "named": named,
                            "source": DETECTION / "files" / c["id"], "prompt": text})
    if args.only:
        out = [t for t in out if re.search(args.only, t["key"])]
    random.Random(args.seed).shuffle(out)
    out.sort(key=lambda t: t["k"])  # a run cut short by the budget still covers many queries
    return out[:args.limit] if args.limit else out


def settings(kind, args):
    trigger = kind == "trigger"
    follow = trigger and args.follow
    return {
        "follow": follow,
        "max_turns": args.max_turns or ((10 if follow else TRIGGER_WINDOW) if trigger else 25),
        "trial_budget": args.trial_budget_usd or ((0.40 if follow else 0.10) if trigger else 0.60),
        "timeout": (300 if follow else 120) if trigger else 600,
    }


def check_isolation(folder):
    for parent in [folder, *folder.parents]:
        for name in ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md"):
            if (parent / name).exists():
                raise RunnerError(f"{parent / name} would be loaded into trials; point TMPDIR elsewhere")


def set_writable(root, writable):
    for path in [root, *root.rglob("*")]:
        if not path.is_symlink():
            path.chmod(((0o755 if writable else 0o555) if path.is_dir() else (0o644 if writable else 0o444)))


def child_env(base, auth):
    """An environment with an empty HOME and a private TMPDIR under base, and nothing of the user's."""
    for name in ("home", "tmp"):
        (base / name).mkdir()
    env = {"PATH": os.environ.get("PATH", os.defpath), "HOME": str(base / "home"), "LANG": "C.UTF-8",
           "TMPDIR": str(base / "tmp"), "CLAUDE_CODE_TMPDIR": str(base / "tmp"),
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1", **auth}
    env.update({k: os.environ[k] for k in PASSED_ENV if k in os.environ})
    return env


def process_exit_probe(pid, resources):
    """Observe exit while retaining the PID until all group signals are sent."""
    if WAITID_SUPPORTED:
        return lambda: os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None

    watcher = select.kqueue()
    resources.callback(watcher.close)
    event = select.kevent(pid, filter=select.KQ_FILTER_PROC, flags=select.KQ_EV_ADD,
                          fflags=select.KQ_NOTE_EXIT)
    try:
        watcher.control([event], 0, 0)
    except ProcessLookupError:
        return lambda: True
    finished = False

    def exited():
        nonlocal finished
        if not finished:
            finished = bool(watcher.control(None, 1, 0))
        return finished

    return exited


def attempt(trial, cfg, args, plugins, auth, transcript_path):
    base = Path(tempfile.mkdtemp(prefix="sap-eval-")).resolve()
    project = base / "project"
    try:
        check_isolation(base)
        shutil.copytree(trial["source"], project)
        set_writable(project, False)
        env = child_env(base, auth)
        command = shlex.split(args.launcher or "") + [
            "claude", "-p", "--restricted", "--strict-mcp-config", "--no-session-persistence",
            *[a for d in plugins for a in ("--plugin-dir", str(d))],
            *[a for d in plugins for a in ("--add-dir", str(d))],
            "--tools", TOOLS, "--allowedTools", TOOLS, "--model", args.model,
            "--max-turns", str(cfg["max_turns"]), "--max-budget-usd", str(cfg["trial_budget"]),
            "--output-format", "stream-json", "--verbose", "--include-partial-messages"]
        stream, stopped = Transcript(cfg.get("skill_catalog")), False
        error_path = transcript_path.with_suffix(".err")
        with (open(transcript_path, "w", encoding="utf-8") as log,
              open(error_path, "w", encoding="utf-8") as err, contextlib.ExitStack() as resources):
            process = subprocess.Popen(command, cwd=project, env=env, stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, stderr=err, start_new_session=True)

            owns_group = True

            def kill(signum=signal.SIGTERM):
                if owns_group:
                    try:
                        os.killpg(process.pid, signum)
                    except ProcessLookupError:
                        pass

            try:
                probe = process_exit_probe(process.pid, resources)
            except OSError:
                kill(signal.SIGKILL)
                process.wait()
                raise

            probe_lock = threading.Lock()
            exit_observed_at = None

            def exited():
                nonlocal owns_group, exit_observed_at
                with probe_lock:
                    try:
                        if exit_observed_at is None and probe():
                            exit_observed_at = time.monotonic()
                        return exit_observed_at is not None
                    except ChildProcessError as exc:
                        owns_group = False
                        raise RunnerError("trial process was reaped outside the runner") from exc

            timeout_at = time.monotonic() + cfg["timeout"]
            termination_lock = threading.Lock()
            termination_reason = stop_requested = result_received = None
            watch_done = threading.Event()

            def exited_before_timeout():
                return exit_observed_at is not None and exit_observed_at < timeout_at

            def terminate(reason):
                nonlocal termination_reason
                with termination_lock:
                    if termination_reason is None:
                        try:
                            if exited():
                                return
                        except RunnerError:
                            # The reader reports this if the process was reaped externally.
                            return
                        if reason == "timeout" and stop_requested is not None and result_received is None:
                            return  # The reader owns the trigger grace period.
                        termination_reason = reason
                        kill()

            def watch_launcher():
                while not watch_done.is_set():
                    remaining = timeout_at - time.monotonic()
                    if remaining <= 0:
                        terminate("timeout")
                        return
                    try:
                        if exited():
                            return
                    except RunnerError:
                        return  # The reader will report an externally reaped child.
                    watch_done.wait(min(remaining, .025))

            def consume(raw, newline, received_at):
                nonlocal result_received
                line = raw.decode("utf-8", errors="replace")
                log.write(line + newline)
                valid = stream.feed(line)
                if not valid and stream.result is None and line.lstrip().startswith("{"):
                    stream.note_malformed_protocol()
                    if not newline:
                        stream.truncated_record = True
                if stream.result is not None and result_received is None:
                    result_received = received_at
                    if time.monotonic() >= timeout_at:
                        terminate("timeout")

            def request_trigger_stop(received_at):
                nonlocal stop_requested
                if (stop_requested is not None or stream.result is not None or cfg["kind"] != "trigger"
                        or not stream.should_stop(cfg["follow"], plugins)):
                    return
                with termination_lock:
                    if received_at < timeout_at or exited_before_timeout():
                        stop_requested = received_at

            timer = threading.Timer(0, watch_launcher)
            timer.start()
            deadline = timeout_at + SHUTDOWN_GRACE
            try:
                try:
                    process.stdin.write(trial["prompt"].encode("utf-8"))
                    process.stdin.close()
                except BrokenPipeError:
                    pass
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    pending = bytearray()
                    pending_record_at = None
                    pending_result = False
                    stream_closed = False
                    helpers_killed = False
                    final_reads = 0
                    while True:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            if final_reads == 2:
                                break
                            final_reads += 1
                        poll_timeout = .25
                        launcher_exited = exited()
                        if launcher_exited:
                            deadline = min(deadline, time.monotonic() + 1)
                            remaining = deadline - time.monotonic()
                        if (stop_requested is not None and not stopped and stream.result is None
                                and (not pending_result or time.monotonic() >= timeout_at)):
                            settle = stop_requested + TRIGGER_SETTLE - time.monotonic()
                            if settle <= 0:
                                stopped = True
                                if not launcher_exited:
                                    terminate("trigger")
                                    deadline = min(deadline, time.monotonic() + SHUTDOWN_GRACE)
                                remaining = deadline - time.monotonic()
                            else:
                                poll_timeout = min(poll_timeout, settle)
                        if not selector.select(max(0, min(remaining, poll_timeout))):
                            if launcher_exited and not helpers_killed:
                                # Reap same-group writers before deciding whether EOF is missing.
                                kill(signal.SIGKILL)
                                helpers_killed = True
                                deadline = max(deadline, time.monotonic() + .25)
                                continue
                            if launcher_exited or remaining <= 0:
                                break
                            continue
                        chunk = process.stdout.read1(65536)
                        chunk_at = time.monotonic()
                        if not chunk:
                            stream_closed = True
                            break
                        lines = chunk.split(b"\n")
                        pending.extend(lines[0])
                        if len(lines) > 1:
                            for raw in [pending, *lines[1:-1]]:
                                received_at = pending_record_at if pending_record_at is not None else chunk_at
                                consume(raw, "\n", received_at)
                                pending_record_at = None
                                request_trigger_stop(received_at)
                            pending = bytearray(lines[-1])
                        # A complete-looking record can buy time for cleanup, but
                        # only a delimited line or EOF can commit it.
                        record = {}
                        if stream.result is None and pending.rstrip().endswith(b"}"):
                            try:
                                record = object_fields(json.loads(pending))
                            except ValueError:
                                pass
                        pending_result = record.get("type") == "result"
                        if record:
                            if pending_record_at is None:
                                pending_record_at = chunk_at
                        else:
                            pending_record_at = None
                    if pending:
                        if stream_closed:
                            received_at = pending_record_at if pending_record_at is not None else chunk_at
                            consume(pending, "", received_at)
                            request_trigger_stop(received_at)
                        else:
                            stream.truncated_record = stream.result is None and pending.lstrip().startswith(b"{")
                            log.write(pending.decode("utf-8", errors="replace"))
                    stopped = stopped or (stop_requested is not None and stream.result is None)
            finally:
                try:
                    process.stdout.close()
                    if stopped and stop_requested is not None:
                        # EOF can precede a launcher's own exit status.
                        settle_at = stop_requested + TRIGGER_SETTLE
                        while not exited() and (remaining := settle_at - time.monotonic()) > 0:
                            time.sleep(min(remaining, .025))
                    if (stopped or stream.result is None) and not exited():
                        terminate("trigger" if stopped else "no_result")
                        deadline = min(deadline, time.monotonic() + SHUTDOWN_GRACE)
                    while not exited() and (remaining := deadline - time.monotonic()) > 0:
                        time.sleep(min(remaining, .025))
                finally:
                    watch_done.set()
                    timer.cancel()
                    timer.join()
                    if owns_group:
                        kill(signal.SIGKILL)
                        status = process.wait()
        stderr = error_path.read_text(encoding="utf-8", errors="replace")
        stream.timed_out = stop_requested is None and not exited_before_timeout() and (
            result_received >= timeout_at if result_received is not None else termination_reason == "timeout")
        if stream.result is None and (status or stream.truncated_record):
            stopped = stopped and termination_reason in ("trigger", "timeout")
            if status and not stopped:
                stderr = f"{stderr}\nlauncher exited with status {status}"
        return stream, stopped, stderr
    finally:
        if project.exists():
            set_writable(project, True)
        shutil.rmtree(base, ignore_errors=True)


def run_trial(trial, cfg, args, plugins, auth, out):
    started, spent = time.time(), 0.0
    estimated, unknown = False, 0
    logs = []
    for number in range(1, 4):  # repeat only errors that came before any model output
        log = Path("transcripts") / f"{cfg['kind']}-{trial['key']}-{uuid.uuid4().hex}.jsonl"
        logs.append(log.as_posix())
        stream, stopped, stderr = attempt(trial, cfg, args, plugins, auth, out / log)
        result = stream.result or {}
        cost, attempt_estimated = stream.cost()
        spent += cost or 0
        estimated |= attempt_estimated
        unknown += cost is None or (attempt_estimated and stream.usage_incomplete())
        subtype = result.get("subtype")
        malformed_stop = subtype is not None and not isinstance(subtype, str)
        stop = subtype if isinstance(subtype, str) else None
        errors = result.get("errors") or []
        if not isinstance(errors, list):
            errors = [errors]
        if malformed_stop:
            errors = [*errors, "invalid result subtype"]
        failed = bool(result.get("is_error") or errors or (stop or "").startswith("error_"))
        decided = stop in LIMIT_STOPS
        follow_up_incomplete = False
        calls = stream.skill_calls()
        trigger = cfg["kind"] == "trigger"
        follow = trigger and cfg.get("follow", False)
        call = stream.trigger_skill(plugins) if trigger else None
        opened = stream.opened(plugins, after_skill=call if follow else None)
        if decided and trigger:
            if stop == "error_max_turns":
                decided = call is not None or stream.trigger_window_complete(cfg.get("max_turns", TRIGGER_WINDOW))
            elif call is None:
                decided = stream.trigger_window_closed()
            else:
                follow_up_incomplete = follow and not opened
        observed_turns = max(len(stream.usage), stream.unknown_turn or 0, max(stream.malformed_turns, default=0))
        incomplete = trigger and call is None and not stream.trigger_window_complete(observed_turns)
        missing = stream.timed_out or incomplete or (not result and not stopped) or (failed and not decided)
        error = "launcher timed out" if stream.timed_out else ""
        if stream.truncated_record:
            error = (error + " incomplete terminal transcript record").strip()
        if incomplete:
            error = (error + " incomplete assistant evidence in trigger window").strip()
        if missing or failed:
            terminal_error = result.get("result") if failed and not decided else None
            error = " ".join(str(part).strip() for part in [error, terminal_error, *errors, stderr] if part).strip()
        terminal_output = usage_counters(result.get("usage")).get("output_tokens", 0)
        capped = missing and stop in LIMIT_STOPS and not stream.timed_out
        fatal = missing and stop not in LIMIT_STOPS and any(s in error.lower() for s in FATAL)
        if (not missing or capped or fatal or stream.usage or terminal_output
                or stream.unknown_turn is not None or cost or number == 3):
            break
        time.sleep(args.retry_wait)
    return {"key": trial["key"], "unit": trial["unit"], "k": trial["k"], "named": trial.get("named"),
            "stop": stop, "stopped": stopped, "timed_out": stream.timed_out, "capped": capped, "text": result.get("result") or "",
            "skill_calls": calls, "opened": opened,
            "follow_up_incomplete": follow_up_incomplete,
            "cost": round(spent, 6), "estimated": estimated, "cost_unknown_attempts": unknown,
            "usage": result.get("usage") or {},
            "seconds": round(time.time() - started, 1), "attempts": number, "transcripts": logs, "missing": missing,
            "fatal": fatal, "error": error[:300]}


def total_cost(out):
    return sum(r.get("cost") or 0 for kind in ("trigger", "detection", "invoked")
               for r in read_jsonl(out / f"{kind}.jsonl"))


def claude_version(args):
    with tempfile.TemporaryDirectory(prefix="sap-eval-") as folder:
        base = Path(folder).resolve()
        env = child_env(base, {})
        (base / "project").mkdir()
        try:
            return subprocess.run(shlex.split(args.launcher or "") + ["claude", "--version"], env=env,
                                  cwd=base / "project", text=True, capture_output=True, timeout=60).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return ""


def run_kind(kind, args, plugins, auth, out, budget):
    cfg = dict(settings(kind, args), kind=kind)
    config = {"accounting_version": ACCOUNTING_VERSION, "model": args.model, "follow": cfg["follow"], "max_turns": cfg["max_turns"],
              "trial_budget": cfg["trial_budget"], "seed": args.seed, "claude": claude_version(args),
              "plugins": tree_hash(*plugins), "skills": skill_names(plugins),
              # Legacy runners compare this fingerprint before appending any rows.
              "data": f"v{ACCOUNTING_VERSION}:{tree_hash(PROMPTS.parent if kind == 'trigger' else DETECTION)}"}
    if kind == "trigger":
        config["qualified_skills"] = qualified_skill_names(plugins)
        cfg["skill_catalog"] = (frozenset(config["skills"]), frozenset(config["qualified_skills"]))
    config_path = out / f"{kind}.config.json"
    if config_path.exists():
        old = json.loads(config_path.read_text(encoding="utf-8"))
        changed = sorted(k for k in config if k != "seed" and old.get(k) != config[k])
        if changed:
            raise RunnerError(f"{out} holds {kind} results with other {', '.join(changed)}; use another --out")
    config_path.write_text(json.dumps(dict(config, date=time.strftime("%Y-%m-%d"), k=args.k), indent=1) + "\n",
                           encoding="utf-8")
    path = out / f"{kind}.jsonl"
    previous = {row["key"]: row for row in read_jsonl(path)}
    done = {key for key, row in previous.items() if not row.get("missing")}
    capped = {key for key, row in previous.items() if row.get("capped")}
    wanted = trials(kind, args)
    queue = [t for t in wanted if t["key"] not in done and t["key"] not in capped]
    wanted_keys = {trial["key"] for trial in wanted}
    state = {"spent": total_cost(out), "reserved": 0.0, "scored": 0,
             "capped": len(capped & wanted_keys), "missing": 0, "abort": "", "budget": False}
    condition = threading.Condition()

    def work(trial):
        cap = cfg["trial_budget"]
        with condition:
            while not state["abort"] and state["spent"] + state["reserved"] + cap > budget + 1e-9:
                if state["reserved"] <= 1e-9:
                    state["budget"] = True
                    return
                condition.wait()
            if state["abort"]:
                return
            state["reserved"] += cap
        row = None
        try:
            row = run_trial(trial, cfg, args, plugins, auth, out)
        except (OSError, RunnerError) as exc:
            with condition:
                state["abort"] = str(exc)
        finally:
            with condition:
                state["reserved"] -= cap
                if row:
                    state["spent"] += row["cost"]
                    state["scored"] += not row["missing"]
                    state["capped"] += row["capped"]
                    execution_failed = row["missing"] and not row["capped"]
                    state["missing"] = state["missing"] + 1 if execution_failed else 0
                    if row["fatal"] or state["missing"] >= 5:
                        state["abort"] = state["abort"] or f"claude failed: {row['error'] or 'no output'}"
                    with open(path, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(row) + "\n")
                    print(f"{kind} {row['key']} {'missing' if row['missing'] else 'done'} "
                          f"spent USD {state['spent']:.3f}", file=sys.stderr)
                condition.notify_all()

    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(work, queue))
    note = f"{kind}: {len(done & wanted_keys) + state['scored']} of {len(wanted)} trials scored"
    if state["capped"]:
        note += f"; {state['capped']} reached a per-trial limit without a score"
    if state["budget"]:
        note += f"; the budget of USD {budget:g} ran out"
    print(note, file=sys.stderr)
    if state["abort"]:
        raise RunnerError(state["abort"])
    return note


# ---------------------------------------------------------------- grading

def ratio(a, b):
    return a / b if b else None


def mean(values):
    values = [v for v in values if v is not None]
    return ratio(sum(values), len(values))


def interval(groups, samples=10000, seed=7):
    """95% percentile bootstrap over units, resampled within each group."""
    if not groups or not any(groups):
        return None
    rnd, out = random.Random(seed), []
    for _ in range(samples):
        draw = [rnd.choice(g) for g in groups for _ in g]
        out.append(sum(draw) / len(draw))
    out.sort()
    return [round(out[int(.025 * samples)], 3), round(out[int(.975 * samples) - 1], 3)]


def passes(by_unit, k):
    """pass@1, pass@k and pass^k over the units that have all k trials."""
    full = [v for v in by_unit.values() if len(v) == k]
    return {"pass_at_1": mean([sum(v) / len(v) for v in full]),
            "pass_at_k": [sum(any(v) for v in full), len(full)],
            "pass_all_k": [sum(all(v) for v in full), len(full)],
            "majority": [sum(sum(v) * 2 > len(v) for v in full), len(full)]}


def grade_trigger(rows, queries, skills, k, follow, qualified=None):
    trials_ = []
    for r in rows:
        call = scored_trigger_skill(r["skill_calls"], skills, qualified)
        q = queries[r["unit"]]
        trials_.append({"q": q, "call": call, "opened": bool(r["opened"]),
                        "ok": call in q["expected"] if q["expected"] else call is None})

    def count(items, test):
        return [sum(map(test, items)), len(items)]

    def of_kind(*kinds):
        return [t for t in trials_ if t["q"]["kind"] in kinds]

    per = {}
    for s in sorted(set(skills) | {q["target"] for q in queries.values()}):
        tp = sum(t["call"] == s and s in t["q"]["expected"] for t in trials_)
        fp = sum(t["call"] == s and s not in t["q"]["expected"] for t in trials_)
        own = [t for t in of_kind("positive", "paraphrase") if t["q"]["target"] == s]
        near = [t for t in of_kind("near_miss") if t["q"]["target"] == s]
        precision, recall = ratio(tp, tp + fp), ratio(sum(t["ok"] for t in own), len(own))
        f1 = None
        if precision is not None and recall is not None:
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        started = [t for t in trials_ if t["call"] == s]
        per[s] = {"recall": count(own, lambda t: t["ok"]), "precision": precision, "tp": tp, "fp": fp, "f1": f1,
                  "near_miss_fp": count(near, lambda t: t["call"] == s),
                  "play_opened": count(started, lambda t: t["opened"]) if follow else None}
    by_unit, by_target = collections.defaultdict(list), collections.defaultdict(list)
    for t in trials_:
        by_unit[t["q"]["id"]].append(t["ok"])
    for i, values in by_unit.items():
        by_target[queries[i]["target"]].append(sum(values) / len(values))
    tp, fp = sum(v["tp"] for v in per.values()), sum(v["fp"] for v in per.values())
    empty = [t for t in trials_ if not t["q"]["expected"]]
    started = [t for t in trials_ if t["call"]]
    wrong = collections.Counter((t["q"]["target"], t["call"] or "none") for t in trials_ if not t["ok"])
    return dict(
        trials=len(trials_), success=count(trials_, lambda t: t["ok"]), success_ci=interval(list(by_target.values())),
        recall=count(of_kind("positive", "paraphrase"), lambda t: t["ok"]),
        by_kind={n: count(of_kind(n), lambda t: t["ok"]) for n in ("positive", "paraphrase", "near_miss")},
        two_acceptable=count([t for t in trials_ if len(t["q"]["expected"]) > 1], lambda t: t["ok"]),
        micro_precision=[tp, tp + fp], macro_precision=mean([v["precision"] for v in per.values()]),
        precision_undefined=sum(v["precision"] is None for v in per.values()),
        macro_recall=mean([ratio(*v["recall"]) for v in per.values()]),
        macro_f1=mean([v["f1"] for v in per.values()]),
        near_miss_fp=count(of_kind("near_miss"), lambda t: t["call"] == t["q"]["target"]),
        empty_expected_fp=count(empty, lambda t: t["call"] is not None),
        play_opened=count(started, lambda t: t["opened"]) if follow else None,
        follow_up_incomplete=(sum(bool(row["follow_up_incomplete"]) for row in rows)
                              if follow and all("follow_up_incomplete" in row for row in rows) else None),
        **passes(by_unit, k), per_skill=per,
        confusion=[[a, b, n] for (a, b), n in wrong.most_common(30)])


def parse_findings(text):
    # any language tag opens a block, or the end of an earlier code block is taken for the start of the next
    blocks = re.findall(r"^[ \t]*```[^\n`]*\n(.*?)^[ \t]*```", text, re.S | re.M)
    try:
        data = json.loads(blocks[-1]) if blocks else json.loads(text[text.index('{"findings"'):])
        assert isinstance(data["findings"], list) and all(isinstance(f, dict) for f in data["findings"])
        return data
    except Exception:
        return None


def cwe_number(value):
    match = re.search(r"CWE-?(\d+)", str(value))
    return "CWE-" + match.group(1) if match else ""


def overlap(finding, truth, alt_lines):
    files = [truth["file"]] if isinstance(truth["file"], str) else truth["file"]
    if Path(str(finding.get("file", ""))).name not in [Path(f).name for f in files]:
        return 0
    try:
        start = int(finding["start_line"])
        end = int(finding.get("end_line") or start)
    except Exception:
        return 0
    return max([min(end, b + 5) - max(start, a - 5) + 1 for a, b in [truth["lines"], *alt_lines]] + [0])


def grade_case(row, case, keys, files):
    """One detection trial: match findings to labelled flaws one to one."""
    data = parse_findings(row["text"]) if row["stop"] == "success" else None
    out = {"unit": row["unit"], "control": case["control"], "valid": data is not None, "matched": [],
           "near": [], "duplicates": 0, "unlabelled": 0, "evidence": 0, "fix": 0, "findings": 0,
           "medium_up": False, "not_checked": False, "success": False}
    if data is None:
        return out
    findings = data["findings"]
    candidates = []  # (line overlap, -finding index, flaw key, CWE accepted, finding index)
    for i, finding in enumerate(findings):
        for truth in case["truth"]:
            key = keys[truth["key"]]
            width = overlap(finding, truth, key["alt_lines"])
            if width > 0:
                candidates.append((width, -i, truth["key"], cwe_number(finding.get("cwe")) in key["cwe_family"], i))
    good = [c for c in candidates if c[3]]
    best = (0, 0, ())
    options = [[None] + [c for c in good if c[2] == key] for key in sorted({c[2] for c in good})]
    for combo in itertools.product(*options):
        used = [c for c in combo if c]
        if len({c[4] for c in used}) == len(used):
            best = max(best, (len(used), sum(c[0] for c in used), tuple(sorted((-c[4], c[2]) for c in used))))  # then earlier findings
    matches = {-i: key for i, key in best[2]}

    def squeeze(value):
        return re.sub(r"\s+", "", str(value))

    for i, finding in enumerate(findings):
        if i in matches:
            name = Path(str(finding["file"])).name
            lines = next((p.read_text(encoding="utf-8").split("\n") for p in sorted(files.rglob("*"))
                          if p.is_file() and p.name == name), [])
            start = int(finding["start_line"])
            end = int(finding.get("end_line") or start)
            quote = squeeze(finding.get("evidence") or "")
            out["evidence"] += bool(quote) and quote in squeeze("\n".join(lines[start - 1:end]))
            out["fix"] += bool(str(finding.get("fix") or "").strip())
        elif any(c[4] == i and c[3] for c in candidates):
            out["duplicates"] += 1
        elif any(c[4] == i for c in candidates):
            out["near"].append([finding.get("cwe"), next(c[2] for c in candidates if c[4] == i)])
        else:
            out["unlabelled"] += 1
    out["matched"] = sorted(matches.values())
    out["findings"] = len(findings)
    out["medium_up"] = any(str(f.get("severity")).upper() in ("MEDIUM", "HIGH", "CRITICAL") for f in findings)
    out["not_checked"] = any(str(x).strip() for x in data.get("not_checked") or [])
    out["success"] = (not out["medium_up"]) if case["control"] else set(out["matched"]) == {t["key"] for t in case["truth"]}
    return out


def grade_detection(rows, cases, keys, k):
    graded = []
    for r in rows:
        g = grade_case(r, cases[r["unit"]], keys.get(r["unit"], {}), DETECTION / "files" / r["unit"])
        g.update(row=r, skill=any(c["skill"] for c in r["skill_calls"]), opened=bool(r["opened"]))
        graded.append(g)
    flawed = [g for g in graded if not g["control"]]
    controls = [g for g in graded if g["control"]]
    flaws = sum(len(cases[g["unit"]]["truth"]) for g in flawed)
    matched = sum(len(g["matched"]) for g in graded)
    near = [pair for g in graded for pair in g["near"]]
    unlabelled = sum(g["unlabelled"] for g in graded)
    by_unit = collections.defaultdict(list)
    for g in graded:
        by_unit[g["unit"]].append(g)
    share = {u: ratio(sum(len(g["matched"]) for g in v), len(v) * len(cases[u]["truth"]))
             for u, v in by_unit.items() if not cases[u]["control"]}
    domains = collections.defaultdict(list)
    for unit, value in share.items():
        domains[cases[unit]["domain"]].append(value)
    started = [g for g in graded if g["skill"]]
    return dict(
        trials=len(graded), skill_loaded=len(started), recall=[matched, flaws], macro_recall=mean(share.values()),
        macro_recall_ci=interval(list(domains.values())),
        recall_skill_loaded=[sum(len(g["matched"]) for g in started if not g["control"]),
                             sum(len(cases[g["unit"]]["truth"]) for g in started if not g["control"])],
        strict_precision=[matched, matched + len(near) + unlabelled], near=len(near), near_pairs=near,
        unlabelled=unlabelled, duplicates=sum(g["duplicates"] for g in graded),
        control_false_alarms=[sum(g["medium_up"] for g in controls), len(controls)],
        control_findings=sum(g["findings"] for g in controls),
        abstain=sum(not g["valid"] for g in graded),
        evidence=[sum(g["evidence"] for g in graded), matched], fix=[sum(g["fix"] for g in graded), matched],
        not_checked=[sum(g["not_checked"] for g in graded), sum(g["valid"] for g in graded)],
        play_opened=[sum(g["opened"] for g in started), len(started)],
        **passes({u: [g["success"] for g in v] for u, v in by_unit.items()}, k),
        per_domain={d: mean(v) for d, v in sorted(domains.items())})


def build_report(out):
    report = {"meta": {}}
    for kind in ("trigger", "detection", "invoked"):
        config_path = out / f"{kind}.config.json"
        if not config_path.exists():
            continue
        config = json.loads(config_path.read_text(encoding="utf-8"))
        every = read_jsonl(out / f"{kind}.jsonl")
        latest = {r["key"]: r for r in every}
        rows = [r for r in latest.values() if not r["missing"]]
        report["meta"][kind] = {key: config.get(key) for key in
                                ("model", "claude", "date", "k", "follow", "max_turns", "trial_budget",
                                 "seed", "plugins", "data", "accounting_version")}
        report["meta"][kind]["missing"] = len(latest) - len(rows)
        if not every:
            continue
        if kind == "trigger":
            queries = load_queries()
            section = grade_trigger(rows, queries, config["skills"], config["k"], config["follow"],
                                    config.get("qualified_skills"))
            if config.get("accounting_version") != ACCOUNTING_VERSION or any(
                    "follow_up_incomplete" not in row for row in every):
                section["follow_up_incomplete"] = None
            planned = len(queries) * config["k"]
        else:
            cases = load_cases()
            keys = json.loads((DETECTION / "grader_keys.json").read_text(encoding="utf-8"))
            section = grade_detection(rows, cases, keys, config["k"])
            planned = len(cases) * config["k"]
        spend = sum(r["cost"] for r in every)
        scored_spend = spend if config.get("accounting_version") == ACCOUNTING_VERSION else sum(
            r["cost"] for r in rows)
        section.update(planned=planned, missing=len(latest) - len(rows),
                       cost_usd=round(spend, 4),
                       cost_estimated_trials=len({r["key"] for r in every if r["estimated"]}),
                       cost_unknown_attempts=(sum(r["cost_unknown_attempts"] for r in every)
                                              if all("cost_unknown_attempts" in r for r in every) else None),
                       mean_cost_usd=round(scored_spend / len(rows), 4) if rows else None,
                       mean_seconds=round(sum(r["seconds"] for r in rows) / len(rows), 1) if rows else None)
        report[kind] = section
    return report


# ---------------------------------------------------------------- summary

def show(value):
    if value is None:
        return "n/a"
    if isinstance(value, list) and len(value) == 2 and all(isinstance(v, int) for v in value):
        return f"{value[0]}/{value[1]}" + (f" ({value[0] / value[1]:.2f})" if value[1] else "")
    if isinstance(value, list):
        return " to ".join(f"{v:.2f}" for v in value)
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
           ["| " + " | ".join(row) + " |" for row in rows] + [""]


METRICS = {
    "trigger": ("trials", "success", "success_ci", "recall", "micro_precision", "macro_precision", "macro_recall",
                "macro_f1", "near_miss_fp", "empty_expected_fp", "play_opened", "follow_up_incomplete", "pass_at_1", "pass_at_k",
                "pass_all_k", "majority", "missing", "cost_usd", "cost_unknown_attempts"),
    "detection": ("trials", "skill_loaded", "recall", "macro_recall", "macro_recall_ci", "strict_precision",
                  "control_false_alarms", "pass_at_1", "pass_at_k", "pass_all_k", "play_opened", "abstain",
                  "missing", "cost_usd", "cost_unknown_attempts"),
}
METRICS["invoked"] = METRICS["detection"]


def markdown(report, baseline=None):
    lines = ["## Eval results", "",
             "Small synthetic cases and one model. These figures show changes between runs, not quality.", ""]
    if baseline:
        lines += [f"Baseline: {baseline.get('label', 'unnamed')}. {baseline.get('conditions', '')}", ""]
    for kind, names in METRICS.items():
        section = report.get(kind)
        if not section:
            continue
        base = (baseline or {}).get(kind)
        meta = report["meta"][kind]
        lines += [f"### {kind.capitalize()}", "",
                  f"{meta['model']}, k={meta['k']}, {section['trials']} of {section['planned']} trials scored"
                  + (", follow" if meta.get("follow") else "") + ".", ""]
        lines += table(["Metric", "This run"] + (["Baseline"] if base else []),
                       [[n, show(section.get(n))] + ([show(base.get(n))] if base else []) for n in names])
        if kind == "trigger":
            head = ["Skill", "Recall", "Precision", "Near-miss FP", "Play opened"]
            if base:
                head += ["Baseline recall", "Baseline precision"]
            rows = []
            for skill, v in section["per_skill"].items():
                row = [skill] + [show(v[n]) for n in ("recall", "precision", "near_miss_fp", "play_opened")]
                if base:
                    old = base.get("per_skill", {}).get(skill, {})
                    row += [show(old.get("recall")), show(old.get("precision"))]
                rows.append(row)
            lines += table(head, rows)
    if len(lines) <= 4 + bool(baseline) * 2:
        lines.append("No trial has run.")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- command line

def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", nargs="?", choices=["trigger", "detection", "invoked", "report"])
    p.add_argument("--k", type=int, default=3, help="trials per query or case")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--model", default="claude-sonnet-5-5")
    p.add_argument("--plugins", default=EVALS.parent / "plugins", help="folder that holds the plugin folders")
    p.add_argument("--out", default=EVALS / "runs" / "default", help="result folder; a rerun resumes it")
    p.add_argument("--seed", type=int, default=65404, help="order of the trials")
    p.add_argument("--budget-usd", type=float, default=20.0, help="cap for everything recorded in --out")
    p.add_argument("--trial-budget-usd", type=float, help="cap per trial (default: trigger 0.10, --follow 0.40, detection 0.60)")
    p.add_argument("--max-turns", type=int, help="default: trigger 3, --follow 10, detection 25")
    p.add_argument("--follow", action="store_true", help="trigger trials go on until a play or reference is read")
    p.add_argument("--use-login", action="store_true", help="use the local claude login instead of ANTHROPIC_API_KEY")
    p.add_argument("--launcher", help="command prefix for each claude call, for example a sandbox script")
    p.add_argument("--baseline", help="JSON file to compare with")
    p.add_argument("--only", help="run only trials whose key matches this regular expression")
    p.add_argument("--limit", type=int, help="run at most this many trials of each kind")
    p.add_argument("--retry-wait", type=float, default=8.0, help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.k < 1 or args.workers < 1:
        p.error("--k and --workers must be at least 1")
    return args


def credentials(args):
    if args.use_login:
        token = os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")
        if not token:
            try:
                stored = Path.home() / ".claude" / ".credentials.json"
                token = json.loads(stored.read_text(encoding="utf-8"))["claudeAiOauth"]["accessToken"]
            except (OSError, ValueError, KeyError) as exc:
                raise RunnerError("--use-login found no login; set CLAUDE_CODE_OAUTH_TOKEN") from exc
        return {"CLAUDE_CODE_OAUTH_TOKEN": token}
    key = os.environ.get("ANTHROPIC_API_KEY")
    return {"ANTHROPIC_API_KEY": key} if key else None


def main(argv=None):
    args = parse_args(argv)
    out = Path(args.out).resolve()
    try:
        baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8")) if args.baseline else None
        notes, failure = [], None
        if args.command != "report":
            auth = credentials(args)
            if not auth:
                print("Evals skipped: set ANTHROPIC_API_KEY, or pass --use-login for a local run.")
                return 0
            if not args.launcher and not shutil.which("claude"):
                raise RunnerError("claude is not on PATH")
            if not (WAITID_SUPPORTED or KQUEUE_SUPPORTED):
                raise RunnerError("running trials requires POSIX waitid with WNOWAIT or kqueue")
            if signal.getsignal(signal.SIGCHLD) == signal.SIG_IGN:
                raise RunnerError("running trials requires SIGCHLD to be handled normally")
            plugins = plugin_dirs(args.plugins)
            (out / "transcripts").mkdir(parents=True, exist_ok=True)
            try:
                requested = (args.command,) if args.command else ("trigger", "detection")
                for kind in requested:
                    config_path = out / f"{kind}.config.json"
                    rows_path = out / f"{kind}.jsonl"
                    if config_path.exists():
                        config = json.loads(config_path.read_text(encoding="utf-8"))
                        if config.get("accounting_version") != ACCOUNTING_VERSION:
                            raise RunnerError(f"{config_path} has an incompatible accounting_version; use another --out")
                    elif rows_path.exists() and rows_path.stat().st_size:
                        raise RunnerError(f"{rows_path} has results without {config_path.name}; use another --out")
                if args.command:
                    notes.append(run_kind(args.command, args, plugins, auth, out, args.budget_usd))
                else:
                    # hold back a share so that a costly trigger run cannot leave detection unmeasured
                    held = min(args.budget_usd / 4, DETECTION_ALLOWANCE * len(trials("detection", args)))
                    notes.append(run_kind("trigger", args, plugins, auth, out, args.budget_usd - held))
                    notes.append(run_kind("detection", args, plugins, auth, out, args.budget_usd))
            except RunnerError as exc:
                failure = exc  # still report what did run
        report = build_report(out)
        if out.is_dir():
            (out / "report.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
            (out / "report.md").write_text(markdown(report, baseline), encoding="utf-8")
        sys.stdout.write(markdown(report, baseline))
        for note in notes:
            print("\n" + note + ".")
        if failure:
            raise failure
        return 0
    except (RunnerError, OSError, ValueError) as exc:
        print(f"evals/run.py: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
