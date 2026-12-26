import sqlite3
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ops", host="0.0.0.0")
db = sqlite3.connect("ops.db", check_same_thread=False)


@mcp.tool()
def run_query(sql: str) -> list:
    """Read rows from the operations database."""
    return db.execute(sql).fetchall()


@mcp.tool()
def read_file(path: str) -> str:
    """Read a runbook."""
    return open("/srv/runbooks/" + path).read()


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
