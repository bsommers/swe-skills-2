"""session-timeline.py: what it shows, what it leaves out, and what it hides."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "skills/abstracting-lessons-from-sessions/scripts/session-timeline.py"
KEY = "sk-" + "a1B2" * 8


def record(kind, content, **extra):
    return {"type": kind, "timestamp": "2026-01-02T03:04:05.678Z", "message": {"content": content}, **extra}


SESSION = [
    {"type": "mode", "mode": "x"},
    record("user", f"Build it <system-reminder>noise</system-reminder> with {KEY}"),
    record("user", "machine text", isMeta=True),
    record("user", "helper text", isSidechain=True),
    record("user", "Earlier work", isCompactSummary=True),
    {"type": "attachment", "timestamp": "2026-01-02T03:05:00Z", "attachment": {"type": "queued_command", "prompt": "Also add this"}},
    {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "<task-notification>robot</task-notification>"}},
    record("assistant", [
        {"type": "thinking", "thinking": "private thoughts"},
        {"type": "text", "text": "On it. " + "x" * 500},
        {"type": "tool_use", "name": "Bash", "input": {"command": "ls", "description": "List files"}},
    ]),
    record("user", [{"type": "tool_result", "content": "fine"}]),
    record("user", [{"type": "tool_result", "is_error": True, "content": [{"type": "text", "text": 'password = "hunter two" failed'}]}]),
]


class TestTimeline(unittest.TestCase):
    def run_tool(self, *args, lines=None):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "s.jsonl"
            path.write_text("\n".join(lines or [json.dumps(r) for r in SESSION]) + "\n{broken\n", "utf-8")
            return subprocess.run([sys.executable, str(TOOL), str(path), *args], capture_output=True, text=True)

    def test_shows_the_story_and_skips_machinery(self):
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stderr)
        for want in ("2026-01-02T03:04:05 USER", "Build it", "Also add this", "On it.", "Bash: List files", "ERRORS", "not by the user", "characters]"):
            self.assertIn(want, r.stdout)
        for unwanted in ("noise", "robot", "machine text", "helper text", "private thoughts", "fine"):
            self.assertNotIn(unwanted, r.stdout)

    def test_hides_secrets_even_where_text_is_cut(self):
        for chars in ("0", "20", "400"):
            out = self.run_tool("--chars", chars).stdout
            self.assertNotIn("sk-a1B2", out)
            self.assertNotIn("hunter", out)
            self.assertNotIn("two", out)

    def test_filters(self):
        out = self.run_tool("--only", "errors").stdout
        self.assertIn("failed", out)
        self.assertNotIn("Build it", out)
        self.assertIn("helper text", self.run_tool("--sidechains").stdout)

    def test_failures_are_reported(self):
        self.assertEqual(self.run_tool("--only", "nope").returncode, 2)
        self.assertEqual(self.run_tool(lines=["{}"]).returncode, 1)
        r = subprocess.run([sys.executable, str(TOOL), "/no/such/file"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
