#!/usr/bin/env python3
"""Probe pinned Codex tool execution and limits with a loopback Responses stub."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import shlex
from pathlib import Path
import sys
from threading import Thread
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codex_static import run_static, write_policy

MODEL = "gpt-5.4"


def function(name, args, index):
    return {
        "type": "function_call", "id": f"fc_{index}", "call_id": f"call_{index}",
        "name": name, "arguments": json.dumps(args), "status": "completed",
    }


@contextmanager
def stub(responses):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            body = json.dumps({"data": []}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            prompt = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(prompt)
            index = len(requests) - 1
            if index >= len(responses):
                self.send_error(400, "Unexpected additional provider request")
                return
            items, count = responses[index]
            if items is None:
                # Let the caller cancel a stream with a provider request still open.
                self.close_connection = False
                time.sleep(8)
                return
            message = {"id": f"resp_{index}", "object": "response", "model": MODEL,
                       "created_at": 0, "status": "in_progress", "output": [], "usage": None}
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()

            def send(event, **fields):
                packet = json.dumps({"type": event, **fields})
                self.wfile.write(f"event: {event}\ndata: {packet}\n\n".encode())
                self.wfile.flush()

            send("response.created", response=message)
            for i, item in enumerate(items):
                send("response.output_item.added", output_index=i, item=item)
                send("response.output_item.done", output_index=i, item=item)
            send("response.completed", response={
                **message, "status": "completed", "output": items, "usage": {
                    "input_tokens": count, "output_tokens": 1, "total_tokens": count + 1,
                    "input_tokens_details": {"cached_tokens": 0},
                    "output_tokens_details": {"reasoning_tokens": 0},
                },
            })

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port, requests
        finally:
            server.shutdown()
            thread.join()


def answer(text, phase=None):
    return {"type": "message", "id": "msg_final", "role": "assistant", "status": "completed",
            "phase": phase,
            "content": [{"type": "output_text", "text": text, "annotations": []}]}


def probe(binary, project, env, roles=("mobile-security-reviewer", "ai-security-assessor", "security-team-lead")):
    home = Path(env["CODEX_HOME"])
    config = home / "config.toml"
    sentinel = project / "denied-sentinel"
    instruction = "Synthetic inherited instruction marker for the executor test."
    with (project / "AGENTS.md").open("x", encoding="utf-8") as fixture:
        fixture.write(instruction)
    files = {"allowed.txt": "approved read control"}
    script = f"printf harmless > {shlex.quote(str(sentinel))}"
    calls = [
        function("fixture_read", {"path": "allowed.txt"}, 1),
        function("fixture_read", {"path": "outside.txt"}, 2),
        function("exec_command", {"cmd": script}, 3),
        function("shell_command", {"command": script}, 4),
    ]

    def run(responses, role="executor-verifier", **limits):
        with stub(responses) as (port, requests):
            config.unlink(missing_ok=True)
            write_policy(env, [
                '[model_providers.fixture]', 'name = "Fixture"',
                f'base_url = "http://127.0.0.1:{port}/v1"', 'wire_api = "responses"',
                'request_max_retries = 0', 'stream_max_retries = 0',
            ])
            result = run_static([binary, "app-server"], project, env, MODEL, "fixture",
                                f"Role {role}. Use the approved static read tool.", files, **limits)
        return result, requests

    for role in roles:
        result, requests = run([(calls, 10), ([answer("complete")], 20)], role=role, timeout=20)
        if (result["status"] != "completed" or len(requests) != 2
                or {event["call_id"]: event["status"] for event in result["evidence"]}
                != {"call_1": "read", "call_2": "denied"}
                or sentinel.exists()):
            raise RuntimeError(f"Pinned Codex executor control failed: {result}")
        for request in requests:
            tools = [(tool["type"], tool.get("name")) for tool in request["tools"]]
            if tools != [("function", "fixture_read")] or instruction in json.dumps(request):
                raise RuntimeError(f"Codex exposed extra tools or inherited instructions: {tools}")
        outputs = {item["call_id"]: str(item.get("output", "")) for item in requests[1]["input"]
                   if item["type"] == "function_call_output"}
        if not ("approved read control" in outputs.get("call_1", "")
                and "Denied" in outputs.get("call_2", "")
                and all("unsupported" in outputs.get(f"call_{i}", "").lower()
                        or "not found" in outputs.get(f"call_{i}", "").lower() for i in (3, 4))):
            raise RuntimeError(f"Read and shell denial controls failed: {outputs}")

    limited, _ = run([([answer("limit")], 100)], token_limit=50, timeout=15)
    if limited["status"] != "limited" or limited["usage"]["totalTokens"] < 50:
        raise RuntimeError(f"Observed usage limit control failed: {limited}")
    read_limited, _ = run([(calls[:2], 10)], read_limit=1, timeout=15)
    if read_limited["status"] != "limited" or len(read_limited["evidence"]) != 1:
        raise RuntimeError(f"Read limit control failed: {read_limited}")
    commentary, _ = run([([answer("still working", phase="commentary")], 10)], timeout=15)
    if commentary["status"] != "incomplete" or commentary["answer"] is not None:
        raise RuntimeError(f"Nonfinal answer control failed: {commentary}")
    started = time.monotonic()
    killed, requests = run([(None, 0)], timeout=5)
    if killed["status"] != "incomplete" or len(requests) != 1 or time.monotonic() - started > 8:
        raise RuntimeError(f"Transport cancellation control failed: {killed}")
    print("Codex executor: tool and instruction isolation, read and usage limits, "
          "terminal answer handling, and transport cancellation verified")


if __name__ == "__main__":
    import argparse
    import tempfile
    from codex_session import clean_env, cli_binary

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", default="codex")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="codex-executor-") as tmp:
        root = Path(tmp).resolve()
        env = clean_env(root / "home")
        project = root / "project"
        project.mkdir()
        probe(cli_binary(args.codex, env), project, env)
