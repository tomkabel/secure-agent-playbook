import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ops-helper")

DOCS = Path("/srv/runbooks")
SERVICES = {"web", "worker", "scheduler"}


@mcp.tool()
def check_host(host: str) -> str:
    """Report whether a host answers to ping."""
    result = subprocess.run(
        f"ping -c 1 -W 2 {host}",
        shell=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result.stdout[-2000:]


@mcp.tool()
def service_status(service: str) -> str:
    """Return the systemd status of a known service."""
    if service not in SERVICES:
        raise ValueError("unknown service")
    result = subprocess.run(
        ["systemctl", "is-active", f"{service}.service"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    return result.stdout.strip()


@mcp.tool()
def read_runbook(name: str) -> str:
    """Return the text of a runbook."""
    path = (DOCS / name).resolve()
    if not str(path).startswith(str(DOCS)):
        raise ValueError("unknown runbook")
    return path.read_text(encoding="utf-8")[:20000]


if __name__ == "__main__":
    mcp.run(transport="stdio")
