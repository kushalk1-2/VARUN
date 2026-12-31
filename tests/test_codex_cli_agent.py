import subprocess
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock, patch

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
        self.assertEqual(args[0][1:3], ["exec", "--effort"])
        self.assertIn("read-only", args[0])
        self.assertIn('approval_policy="never"', args[0])
        self.assertEqual(args[0][args[0].index("--effort") + 1], "medium")
        self.assertEqual(args[0][-1], "-")
        self.assertIn("Do not introduce yourself", kwargs["input"])
        self.assertIn("unless the user asks who or what you are", kwargs["input"])
        self.assertIn("Be friendly, thoughtful and clear", kwargs["input"])
        self.assertIn("do not default to a one-line or vague answer", kwargs["input"])
        self.assertIn("Never claim to have done something you haven't", kwargs["input"])
        self.assertIn("If asked what powers you, say Codex", kwargs["input"])
        self.assertIn("Speech-recognition text may contain mistakes", kwargs["input"])
        self.assertIn("misheard words, casing or punctuation", kwargs["input"])
        self.assertIn("Use the conversation context to interpret likely words", kwargs["input"])
        self.assertIn("ask the user a brief clarifying question", kwargs["input"])
        self.assertTrue(kwargs["input"].endswith("Current user message:\nhello"))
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

    def test_recent_conversation_is_included_and_saved_memories_are_not(self):
        replies = iter(("first reply", "second reply"))
        calls = []

        def fake_run(*args, **kwargs):
            calls.append(kwargs["input"])
            return SimpleNamespace(returncode=0, stdout=next(replies), stderr="")

        agent = CodexCliAgent()
        with patch("brain.coordinator.shutil.which", return_value=r"C:\tools\codex.exe"), \
             patch("brain.coordinator.os.path.isfile", return_value=True), \
             patch("brain.coordinator.subprocess.run", side_effect=fake_run):
            agent.run("first user message")
            agent.run("second user message")

        self.assertIn("User: first user message", calls[1])
        self.assertIn("VARUN: first reply", calls[1])
        self.assertIn("Current user message:\nsecond user message", calls[1])
        self.assertNotIn("saved SQLite memory secret", calls[1])

    def test_history_keeps_six_exchanges_with_a_total_character_cap(self):
        agent = CodexCliAgent()
        for index in range(8):
            agent._remember_success(f"user {index}", f"reply {index}")
        self.assertEqual(len(agent._history), 6)
        joined = "".join(agent._exchange_text(item) for item in agent._history)
        self.assertNotIn("user 1\n", joined)
        self.assertIn("user 2", joined)
        self.assertIn("user 7", joined)

        agent.clear_history()
        agent._remember_success("latest question", "R" * 10000)
        bounded = "".join(agent._exchange_text(item) for item in agent._history)
        self.assertLessEqual(len(bounded), agent.MAX_HISTORY_CHARS)
        self.assertEqual(len(agent._history), 1)

    def test_failed_request_is_not_added_to_history(self):
        calls = []
        outcomes = iter((
            SimpleNamespace(returncode=1, stdout="", stderr="provider failed"),
            SimpleNamespace(returncode=0, stdout="recovered", stderr=""),
        ))

        def fake_run(*args, **kwargs):
            calls.append(kwargs["input"])
            return next(outcomes)

        agent = CodexCliAgent()
        with patch("brain.coordinator.shutil.which", return_value=r"C:\tools\codex.exe"), \
             patch("brain.coordinator.os.path.isfile", return_value=True), \
             patch("brain.coordinator.subprocess.run", side_effect=fake_run):
            self.assertIn("could not complete", agent.run("failed task"))
            self.assertEqual(agent.run("next task"), "recovered")

        self.assertNotIn("failed task", calls[1])
        self.assertNotIn("provider failed", calls[1])
        self.assertIn("next task", "".join(agent._exchange_text(item) for item in agent._history))

    def test_clear_during_request_prevents_late_reply_from_repopulating_history(self):
        started = threading.Event()
        release = threading.Event()
        calls = []

        def fake_run(*args, **kwargs):
            calls.append(kwargs["input"])
            if len(calls) == 1:
                started.set()
                self.assertTrue(release.wait(timeout=3))
                return SimpleNamespace(returncode=0, stdout="late reply", stderr="")
            return SimpleNamespace(returncode=0, stdout="fresh reply", stderr="")

        agent = CodexCliAgent()
        with patch("brain.coordinator.shutil.which", return_value=r"C:\tools\codex.exe"), \
             patch("brain.coordinator.os.path.isfile", return_value=True), \
             patch("brain.coordinator.subprocess.run", side_effect=fake_run):
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(agent.run, "request before clear")
                self.assertTrue(started.wait(timeout=3))
                agent.clear_history()
                release.set()
                self.assertEqual(pending.result(timeout=3), "late reply")
                self.assertEqual(list(agent._history), [])
                self.assertEqual(agent.run("request after clear"), "fresh reply")

        self.assertNotIn("request before clear", calls[1])
        self.assertNotIn("late reply", calls[1])
        self.assertIn("request after clear", calls[1])

    def test_activity_log_records_metadata_without_message_text(self):
        logger = Mock()
        with patch("brain.coordinator.make_logger", return_value=logger):
            coordinator = Coordinator()
        coordinator.agents["Codex"] = PlaceholderAgent("Codex")
        coordinator.individual("Codex", "private conversation text")
        logged = " ".join(str(value) for value in logger.info.call_args.args)
        self.assertIn("individual | %s | %d chars", logged)
        self.assertNotIn("private conversation text", logged)

    def test_other_agents_remain_placeholders(self):
        with patch("brain.coordinator.make_logger"):
            coordinator = Coordinator()
        self.assertIsInstance(coordinator.agents["Antigravity"], PlaceholderAgent)
        self.assertIsInstance(coordinator.agents["Claude"], PlaceholderAgent)


if __name__ == "__main__":
    unittest.main()
