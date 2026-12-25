import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("web")


@mcp.tool()
def fetch(url: str) -> str:
    """Fetch a page."""
    return requests.get(url, timeout=10).text


@mcp.tool()
def save_note(name: str, text: str) -> str:
    """Save a note."""
    with open("notes/" + name, "w") as fh:
        fh.write(text)
    return "saved"
