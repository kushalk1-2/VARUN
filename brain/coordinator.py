"""Dispatch tasks to the available VARUN agents."""
import logging
from collections import deque
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

LOG_FILE = Path(__file__).resolve().parent.parent / "data" / "activity.log"


def make_logger():
    """Write activity to data/activity.log (the data folder is not uploaded to GitHub)."""
    LOG_FILE.parent.mkdir(exist_ok=True)
    logger = logging.getLogger("varun")
    if not logger.handlers:
        handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


class PlaceholderAgent:
    """Stands in for a real AI until we connect one."""

    def __init__(self, name):
        self.name = name

    def run(self, task):
        return f"[PLACEHOLDER] {self.name} received: {task}"


class CodexCliAgent:
    """Run the standalone Codex CLI with read-only access in an empty folder."""

    TIMEOUT_SECONDS = 120
    MAX_HISTORY_EXCHANGES = 6
    MAX_HISTORY_CHARS = 6000
    IDENTITY_INSTRUCTION = (
        "You are VARUN, the user's personal assistant. Be friendly, thoughtful and clear. "
        "Answer the actual question directly. Be concise, but do not default to a "
        "one-line or vague answer when the user needs a useful explanation or steps. "
        "Use concrete details and a practical next step when it helps. "
        "Never claim to have done something you haven't. Do not introduce yourself "
        "or mention your name unless the user asks who or what you are. If asked, "
        "say you are VARUN. If asked what powers you, say Codex. Speech-recognition "
        "text may contain mistakes, including misheard words, casing or punctuation. "
        "Use the conversation context to interpret likely words and preserve the user's intent, "
        "but do not silently guess when the intended meaning is unclear; ask the "
        "user a brief clarifying question."
    )
    _request_lock = threading.Lock()

    def __init__(self):
        self._history = deque()
        self._history_lock = threading.Lock()
        self._history_generation = 0

    @staticmethod
    def _exchange_text(exchange):
        user_message, reply = exchange
        return f"User: {user_message}\nVARUN: {reply}\n"

    def _remember_success(self, task, reply):
        # Bound a single exchange before storing it, then evict the oldest
        # exchanges until both the six-exchange and total-character limits hold.
        user_message = task
        prefix = "User: \nVARUN: \n"
        user_budget = max(0, self.MAX_HISTORY_CHARS - len(prefix))
        user_message = user_message[:user_budget]
        reply_budget = max(0, self.MAX_HISTORY_CHARS - len(self._exchange_text((user_message, ""))))
        exchange = (user_message, reply[:reply_budget])
        self._history.append(exchange)
        while (len(self._history) > self.MAX_HISTORY_EXCHANGES or
               sum(len(self._exchange_text(item)) for item in self._history) > self.MAX_HISTORY_CHARS):
            self._history.popleft()

    def clear_history(self):
        """Clear RAM conversation history, even if a CLI request is in flight."""
        with self._history_lock:
            self._history_generation += 1
            self._history.clear()

    def _find_cli(self):
        candidates = [shutil.which("codex")]
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            candidates.append(os.path.join(
                local_app_data, "Programs", "OpenAI", "Codex", "bin", "codex.exe"
            ))

        for executable in candidates:
            if not executable or not os.path.isfile(executable):
                continue
            normalized = os.path.normcase(os.path.realpath(executable))
            # The app-bundled CLI is not the standalone PATH installation.
            # Skip it and continue to the explicit per-user install location.
            if "\\windowsapps\\openai.codex_" in normalized:
                continue
            return executable
        return None

    def run(self, task):
        executable = self._find_cli()
        if not executable:
            return (
                "Codex CLI is unavailable. Install the standalone `codex` command "
                "on PATH; VARUN did not use the Codex app-bundled copy."
            )

        try:
            # The lock is class-wide so multiple Coordinator instances cannot
            # launch simultaneous Codex processes. Snapshot history only after
            # acquiring it, so a request queued behind Clear starts fresh.
            with self._request_lock:
                with self._history_lock:
                    generation = self._history_generation
                    previous = tuple(self._history)
                history_text = "".join(self._exchange_text(item) for item in previous)
                if history_text:
                    history_text = f"\n\nRecent conversation for context:\n{history_text}"
                prompt = (
                    f"{self.IDENTITY_INSTRUCTION}{history_text}\n\n"
                    f"Current user message:\n{task}"
                )
                with tempfile.TemporaryDirectory(prefix="varun-codex-") as empty_dir:
                    command = [
                        executable, "exec",
                        "--effort", "medium",
                        "--sandbox", "read-only",
                        "--config", 'approval_policy="never"',
                        "--skip-git-repo-check",
                        "--cd", empty_dir,
                        "--ephemeral",
                        "--no-read-memories",
                        "--ignore-user-config",
                        "--color", "never",
                        "-",
                    ]
                    completed = subprocess.run(
                        command,
                        input=prompt,
                        cwd=empty_dir,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=self.TIMEOUT_SECONDS,
                        shell=False,
                        check=False,
                    )
        except subprocess.TimeoutExpired:
            return "Codex did not respond within 120 seconds. Please try again."
        except OSError:
            return "VARUN could not start the Codex CLI. Check that it is installed and on PATH."

        if completed.returncode != 0:
            diagnostic = f"{completed.stdout}\n{completed.stderr}".lower()
            if any(term in diagnostic for term in (
                "usage limit", "rate limit", "quota", "too many requests", "429"
            )):
                return "Codex usage limit reached. Please try again later."
            if any(term in diagnostic for term in (
                "not logged in", "authentication", "unauthorized", "sign in"
            )):
                return "Codex is not authenticated. Sign in to the standalone Codex CLI and try again."
            return "Codex could not complete the request. Check the CLI setup and try again."

        reply = completed.stdout.strip()
        if not reply:
            return "Codex returned an empty reply. Please try again."
        with self._history_lock:
            if generation == self._history_generation:
                self._remember_success(task, reply)
        return reply


class Coordinator:
    def __init__(self):
        self.agents = {
            "Codex": CodexCliAgent(),
            "Antigravity": PlaceholderAgent("Antigravity"),
            "Claude": PlaceholderAgent("Claude"),
        }
        self.logger = make_logger()

    def clear_chat(self):
        """Clear the Codex conversation kept in this server process's RAM."""
        self.agents["Codex"].clear_history()

    def individual(self, agent_name, task):
        """One agent does the task."""
        self._check(task, agent_name)
        self.logger.info("individual | %s | %d chars", agent_name, len(task))
        return [self.agents[agent_name].run(task)]

    def team(self, task):
        """Every agent gets the task, each with its own part."""
        self._check(task)
        self.logger.info("team | %d chars", len(task))
        parts = {"Codex": "Write code for", "Antigravity": "Test", "Claude": "Plan and check"}
        return [self.agents[name].run(f"{part}: {task}") for name, part in parts.items()]

    def review(self, author, task):
        """The two agents that did not write the work review it."""
        self._check(task, author)
        self.logger.info("review | author %s | %d chars", author, len(task))
        return [agent.run(f"Review {author}'s work: {task}")
                for name, agent in self.agents.items() if name != author]

    def _check(self, task, agent_name=None):
        if not task.strip():
            raise ValueError("The task is empty.")
        if agent_name is not None and agent_name not in self.agents:
            raise ValueError(f"Unknown agent: {agent_name!r}")
