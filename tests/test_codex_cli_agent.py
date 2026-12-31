import subprocess
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch

from brain.coordinator import CodexCliAgent, Coordinator, PlaceholderAgent


class CodexCliAgentTests(unittest.TestCase):
    def test_invocation_uses_stdin_read_only_empty_directory_and_no_shell(self):
        empty_during_run = []

        def fake_run(*args, **kwargs):
            from pathlib import Path
            empty_during_run.extend(Path(kwargs["cwd"]).iterdir())
            return SimpleNamespace(returncode=0, stdout="  reply only  \n", stderr="progress")

        with patch("brain.coordinator.shutil.which", return_value=r"C:\tools\codex.exe"), \
             patch("brain.coordinator.os.path.isfile", return_value=True), \
             patch("brain.coordinator.subprocess.run", side_effect=fake_run) as run:
            self.assertEqual(CodexCliAgent().run("hello"), "reply only")
        args, kwargs = run.call_args
        self.assertEqual(args[0][0], r"C:\tools\codex.exe")
        self.assertEqual(args[0][1:3], ["exec", "--sandbox"])
        self.assertIn("read-only", args[0])
        self.assertIn('approval_policy="never"', args[0])
        self.assertEqual(args[0][-1], "-")
        self.assertIn("Call yourself VARUN", kwargs["input"])
        self.assertIn("Be friendly and brief", kwargs["input"])
        self.assertIn("Never claim to have done something you haven't", kwargs["input"])
        self.assertIn("If asked what powers you, say Codex", kwargs["input"])
        self.assertTrue(kwargs["input"].endswith("User message:\nhello"))
        self.assertEqual(kwargs["cwd"], args[0][args[0].index("--cd") + 1])
        self.assertEqual(empty_during_run, [])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["timeout"], 120)

    def test_bundled_windowsapps_copy_is_rejected(self):
        bundled = r"C:\Program Files\WindowsApps\OpenAI.Codex_1\app\resources\codex.exe"
        with patch("brain.coordinator.shutil.which", return_value=bundled), \
             patch.dict("brain.coordinator.os.environ", {"LOCALAPPDATA": ""}):
            self.assertIsNone(CodexCliAgent()._find_cli())

    def test_falls_back_to_localappdata_standalone_install(self):
        expected = r"C:\Users\example\AppData\Local\Programs\OpenAI\Codex\bin\codex.exe"
        with patch("brain.coordinator.shutil.which", return_value=None), \
             patch.dict("brain.coordinator.os.environ", {"LOCALAPPDATA": r"C:\Users\example\AppData\Local"}), \
             patch("brain.coordinator.os.path.isfile", return_value=True):
            self.assertEqual(CodexCliAgent()._find_cli(), expected)

    def test_missing_cli_has_clear_message(self):
        with patch("brain.coordinator.shutil.which", return_value=None), \
             patch.dict("brain.coordinator.os.environ", {"LOCALAPPDATA": ""}):
            self.assertIn("standalone `codex` command", CodexCliAgent().run("hello"))

    def test_timeout_and_usage_limit_messages(self):
        with patch("brain.coordinator.shutil.which", return_value=r"C:\tools\codex.exe"), \
             patch("brain.coordinator.os.path.isfile", return_value=True), \
             patch("brain.coordinator.subprocess.run", side_effect=subprocess.TimeoutExpired("codex", 120)):
            self.assertIn("120 seconds", CodexCliAgent().run("hello"))
        with patch("brain.coordinator.shutil.which", return_value=r"C:\tools\codex.exe"), \
             patch("brain.coordinator.os.path.isfile", return_value=True), \
             patch("brain.coordinator.subprocess.run", return_value=SimpleNamespace(returncode=1, stdout="", stderr="usage limit reached")):
            self.assertIn("usage limit", CodexCliAgent().run("hello"))

    def test_only_one_codex_request_runs_at_a_time(self):
        active = 0
        maximum = 0
        guard = threading.Lock()

        def fake_run(*args, **kwargs):
            nonlocal active, maximum
            with guard:
                active += 1
                maximum = max(maximum, active)
            time.sleep(0.05)
            with guard:
                active -= 1
            return SimpleNamespace(returncode=0, stdout="ok", stderr="")

        with patch("brain.coordinator.shutil.which", return_value=r"C:\tools\codex.exe"), \
             patch("brain.coordinator.os.path.isfile", return_value=True), \
             patch("brain.coordinator.subprocess.run", side_effect=fake_run):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: CodexCliAgent().run("hello"), range(2)))
        self.assertEqual(results, ["ok", "ok"])
        self.assertEqual(maximum, 1)

    def test_other_agents_remain_placeholders(self):
        with patch("brain.coordinator.make_logger"):
            coordinator = Coordinator()
        self.assertIsInstance(coordinator.agents["Antigravity"], PlaceholderAgent)
        self.assertIsInstance(coordinator.agents["Claude"], PlaceholderAgent)


if __name__ == "__main__":
    unittest.main()
