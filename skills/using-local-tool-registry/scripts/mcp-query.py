#!/usr/bin/env python3
"""List or call tools on an MCP server running on this computer, without an MCP client.

Usage: mcp-query.py URL                          list the tools
       mcp-query.py URL TOOL '{"key": "value"}'  call one
Example: mcp-query.py http://127.0.0.1:8000/mcp search '{"query": "audio"}'
"""

import json
import sys
import urllib.request
from typing import Any
from urllib.parse import urlparse


class Mcp:
    def __init__(self, url: str) -> None:
        if urlparse(url).hostname not in ("127.0.0.1", "localhost"):
            raise SystemExit("only servers on this computer")
        self.url = url
        self.session: dict[str, str] = {}
        client = {"name": "mcp-query", "version": "1"}
        hello = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
        self.send("initialize", hello)
        self.send("notifications/initialized", None, reply=False)

    def send(self, method: str, params: Any = None, reply: bool = True) -> dict[str, Any]:
        body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if reply:
            body["id"] = 1
        kinds = "application/json, text/event-stream"
        headers = {"Content-Type": "application/json", "Accept": kinds, **self.session}
        request = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=30) as r:
            if r.headers.get("mcp-session-id"):
                self.session["mcp-session-id"] = r.headers["mcp-session-id"]
            text = r.read().decode()
        events = [line[5:] for line in text.splitlines() if line.startswith("data:")]
        return json.loads(events[-1] if events else text) if text.strip() else {}


def main(argv: list[str]) -> int:
    if not 1 <= len(argv) <= 3 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    mcp = Mcp(argv[0])
    if len(argv) == 1:
        for tool in mcp.send("tools/list")["result"]["tools"]:
            args = ", ".join(tool["inputSchema"].get("properties", {}))
            print(f"{tool['name']}({args})\n    {tool.get('description', '').strip()[:200]}")
        return 0
    arguments = json.loads(argv[2]) if len(argv) == 3 else {}
    reply = mcp.send("tools/call", {"name": argv[1], "arguments": arguments})
    if "error" in reply:
        print(reply["error"], file=sys.stderr)
        return 1
    for part in reply["result"].get("content", []):
        print(part.get("text", ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
