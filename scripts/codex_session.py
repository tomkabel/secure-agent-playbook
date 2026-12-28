"""Minimal stdio client for the pinned Codex app-server on Linux."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
from threading import Timer

CODEX_VERSION = "0.179.0"
MARKETPLACE = "agent-security-playbook"
PLUGINS = ("ai-security-skills", "code-security-skills")


def clean_env(home):
    codex_home = home / ".codex"
    codex_home.mkdir(parents=True, exist_ok=True)
    # The npm-pinned launcher uses /usr/bin/env node, including on setup-node runners.
    node = shutil.which("node")
    path = os.pathsep.join((str(Path(node).absolute().parent), os.defpath)) if node else os.defpath
    return {
        "HOME": str(home), "CODEX_HOME": str(codex_home), "PATH": path,
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
    }


def cli_binary(value, env):
    binary = shutil.which(value)
    if not binary:
        raise RuntimeError(f"Codex CLI not found: {value}")
    binary = str(Path(binary).absolute())
    version = subprocess.check_output([binary, "--version"], env=env, text=True, timeout=15)
    if version.strip() != f"codex-cli {CODEX_VERSION}":
        raise RuntimeError(f"Expected codex-cli {CODEX_VERSION}, got {version.strip()}")
    return binary


def install(binary, env, cwd, source, plugins=PLUGINS, ref=None):
    def run(*args):
        command = [binary, "plugin", *args, "--json"]
        return json.loads(subprocess.check_output(command, cwd=cwd, env=env, timeout=120))

    ref_args = ["--ref", ref] if ref else []
    market = run("marketplace", "add", str(source), *ref_args)
    if market["marketplaceName"] != MARKETPLACE:
        raise RuntimeError("Unexpected Codex marketplace")
    installed = {}
    for plugin in plugins:
        package = run("add", f"{plugin}@{MARKETPLACE}")
        root = Path(package["installedPath"]).resolve(strict=True)
        cache = Path(env["CODEX_HOME"]) / "plugins/cache" / MARKETPLACE / plugin
        if package["pluginId"] != f"{plugin}@{MARKETPLACE}" or root.parent != cache:
            raise RuntimeError(f"Unexpected installation path for {plugin}")
        installed[plugin] = root
    return installed


class AppServer:
    def __init__(self, command, cwd, env, timeout):
        self.command = command
        self.cwd = cwd
        self.env = env
        self.timeout = timeout
        self.request_id = 0

    def __enter__(self):
        self.proc = subprocess.Popen(
            self.command, cwd=self.cwd, env=self.env, start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
        )
        self.timer = Timer(self.timeout, self.stop)
        self.timer.start()
        return self

    def __exit__(self, *exc):
        self.timer.cancel()
        self.stop()
        self.timer.join()
        self.proc.wait(timeout=5)
        self.proc.stdin.close()
        self.proc.stdout.close()

    def stop(self):
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def send(self, **message):
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()

    def receive(self):
        line = self.proc.stdout.readline(2_000_001)
        if not line:
            raise RuntimeError("Codex transport closed before completion (including time limit)")
        if len(line) > 2_000_000:
            raise RuntimeError("Codex event exceeded transport limit")
        return json.loads(line)

    def request(self, method, params):
        self.request_id += 1
        self.send(id=self.request_id, method=method, params=params)
        return self.request_id

    def call(self, method, params):
        request = self.request(method, params)
        while True:
            message = self.receive()
            if message.get("id") == request and "method" not in message:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error'].get('code')} {message['error'].get('message')}")
                return message["result"]
            if "method" in message and "id" in message:
                raise RuntimeError(f"Unexpected Codex server request: {message['method']}")

    def initialize(self):
        result = self.call("initialize", {
            "clientInfo": {"name": "secure-agent-playbook", "version": "1"},
            "capabilities": {"experimentalApi": True},
        })
        if Path(result["codexHome"]) != Path(self.env["CODEX_HOME"]):
            raise RuntimeError("Codex loaded a different profile")
        self.send(method="initialized")

    def skills(self):
        data = self.call("skills/list", {"cwds": [str(self.cwd)], "forceReload": True})["data"]
        if len(data) != 1 or Path(data[0]["cwd"]) != self.cwd or data[0]["errors"]:
            raise RuntimeError("Codex skill discovery failed for the isolated project")
        return data[0]["skills"]
