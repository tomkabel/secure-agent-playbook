"""Minimal stdio client for the pinned Codex app-server on Linux."""
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
from threading import Event, Timer

CODEX_VERSION = "0.179.0"
MARKETPLACE = "agent-security-playbook"
PLUGINS = ("ai-security-skills", "code-security-skills")


def kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def cli_output(command, cwd, env, timeout):
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, start_new_session=True) as proc:
        try:
            output, _ = proc.communicate(timeout=timeout)
        except BaseException:
            kill_group(proc)
            raise
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, command, output=output)
        return output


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
    version = cli_output([binary, "--version"], env["HOME"], env, timeout=15).decode("utf-8")
    if version.strip() != f"codex-cli {CODEX_VERSION}":
        raise RuntimeError(f"Expected codex-cli {CODEX_VERSION}, got {version.strip()}")
    return binary


def install(binary, env, cwd, source, plugins=PLUGINS, ref=None):
    def run(*args):
        command = [binary, "plugin", *args, "--json"]
        return json.loads(cli_output(command, cwd, env, timeout=120))

    if Path(source).exists():
        source = Path(source).resolve()
        if ref:
            raise ValueError("A marketplace ref requires a Git URL")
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
        if any(path.is_symlink() for path in root.rglob("*")):
            raise RuntimeError(f"Unexpected symlink in installed plugin: {plugin}")
        installed[plugin] = root
    return installed


def installed_skill(plugin, root, name, catalog):
    path = root / "skills" / name / "SKILL.md"
    qualified = f"{plugin}:{name}"
    matches = [s for s in catalog if s["name"] == qualified]
    if (len(matches) != 1 or not matches[0]["enabled"] or Path(matches[0]["path"]) != path
            or matches[0].get("pluginId") != f"{plugin}@{MARKETPLACE}" or not path.is_file()):
        raise RuntimeError(f"Skill not discovered from the installed package: {qualified}")
    return path


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def write_report(path, report):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
        json.dump(report, out, indent=2)
        out.write("\n")


class AppServer:
    def __init__(self, command, cwd, env, timeout):
        self.command = command
        self.cwd = cwd
        self.env = env
        self.timeout = timeout
        self.request_id = 0
        self.expired = Event()

    def __enter__(self):
        self.transport, child = socket.socketpair()
        try:
            with child:
                self.proc = subprocess.Popen(
                    self.command, cwd=self.cwd, env=self.env, start_new_session=True,
                    stdin=child, stdout=child, stderr=subprocess.DEVNULL,
                )
        except BaseException:
            self.transport.close()
            raise
        self.reader = self.transport.makefile("rb")
        self.timer = Timer(self.timeout, self.expire)
        self.timer.start()
        return self

    def __exit__(self, *exc):
        self.timer.cancel()
        self.timer.join()
        try:
            kill_group(self.proc)
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired as timeout:
                raise RuntimeError("Codex process did not terminate after cancellation") from timeout
        finally:
            self.reader.close()
            self.transport.close()

    def expire(self):
        self.expired.set()
        # Interrupt local I/O even if another process still holds the peer endpoint.
        try:
            self.transport.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        finally:
            kill_group(self.proc)

    def send(self, **message):
        self.transport.sendall((json.dumps(message) + "\n").encode("utf-8"))

    def receive(self):
        line = self.reader.readline(2_000_001)
        if self.expired.is_set():
            raise RuntimeError("Codex transport deadline reached")
        if not line:
            raise RuntimeError("Codex transport closed before completion")
        if len(line) > 2_000_000:
            raise RuntimeError("Codex event exceeded transport limit")
        if not line.endswith(b"\n"):
            raise RuntimeError("Incomplete Codex transport frame")
        message = json.loads(line.decode("utf-8"), object_pairs_hook=unique_object)
        if not isinstance(message, dict):
            raise ValueError("Codex transport frame must be a JSON object")
        return message

    def request(self, method, params):
        self.request_id += 1
        self.send(id=self.request_id, method=method, params=params)
        return self.request_id

    def call(self, method, params):
        request = self.request(method, params)
        while True:
            message = self.receive()
            if type(message.get("id")) is int and message["id"] == request and "method" not in message:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error'].get('code')} {message['error'].get('message')}")
                return message["result"]
            if "id" in message:
                raise RuntimeError("Unexpected Codex server request or response")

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
