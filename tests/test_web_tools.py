"""Run the Node test suites of the web skills, and test mcp-query.py against a local fake server."""
import json
import shutil
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "skills"
SWEEP = SKILLS / "sweeping-web-uis" / "scripts"
BUILD = SKILLS / "checking-web-builds" / "scripts"
MCP = SKILLS / "using-local-tool-registry" / "scripts" / "mcp-query.py"


def node_major():
    if not shutil.which("node"):
        return 0
    out = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout
    return int(out.strip().lstrip("v").split(".")[0] or 0)


@unittest.skipIf(node_major() < 20, "needs Node 20 or later")
class TestNodeTools(unittest.TestCase):
    def node(self, folder, *args):
        r = subprocess.run(["node", "--test", *args], cwd=folder, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-1000:])

    def test_build_check(self):
        self.node(BUILD)

    def test_ui_sweep_helpers(self):
        self.node(SWEEP, "--test-name-pattern=options and helpers")

    @unittest.skipUnless((SWEEP / "node_modules").is_dir(), "run `npm ci` in sweeping-web-uis/scripts for the browser tests")
    def test_ui_sweep_in_a_browser(self):
        self.node(SWEEP, "--test-name-pattern=in a real browser")


class FakeMcp(BaseHTTPRequestHandler):
    def do_POST(self):
        msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        results = {
            "initialize": {},
            "tools/list": {"tools": [{"name": "search", "description": "Find it", "inputSchema": {"properties": {"query": {}}}}]},
            "tools/call": {"content": [{"type": "text", "text": f"called {msg.get('params', {}).get('arguments')}"}]},
        }
        ok = msg["method"] == "initialize" or self.headers.get("mcp-session-id") == "s1"
        body = f"data: {json.dumps({'result': results.get(msg['method'], {})})}\n\n".encode() if "id" in msg else b""
        self.send_response(200 if ok else 400)
        self.send_header("mcp-session-id", "s1")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class TestMcpQuery(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, str(MCP), *args], capture_output=True, text=True, timeout=30)

    def test_list_and_call(self):
        server = HTTPServer(("127.0.0.1", 0), FakeMcp)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/mcp"
        self.assertIn("search(query)", self.run_tool(url).stdout)
        self.assertIn("called {'query': 'x'}", self.run_tool(url, "search", '{"query": "x"}').stdout)

    def test_other_hosts_are_refused(self):
        r = self.run_tool("http://mcp.example/")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("only servers on this computer", r.stderr)


if __name__ == "__main__":
    unittest.main()
