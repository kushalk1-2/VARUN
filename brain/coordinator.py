"""Dispatch tasks to the available VARUN agents."""
import logging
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
    IDENTITY_INSTRUCTION = (
        "You are VARUN, the user's personal assistant. Call yourself VARUN. "
        "Be friendly and brief. Never claim to have done something you haven't. "
        "If asked what powers you, say Codex."
    )
    _request_lock = threading.Lock()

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
            # launch simultaneous Codex processes.
            with self._request_lock:
                with tempfile.TemporaryDirectory(prefix="varun-codex-") as empty_dir:
                    command = [
                        executable, "exec",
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
                        input=f"{self.IDENTITY_INSTRUCTION}\n\nUser message:\n{task}",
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
        return reply


class Coordinator:
    def __init__(self):
        self.agents = {
            "Codex": CodexCliAgent(),
            "Antigravity": PlaceholderAgent("Antigravity"),
            "Claude": PlaceholderAgent("Claude"),
        }
        self.logger = make_logger()

    def individual(self, agent_name, task):
        """One agent does the task."""
        self._check(task, agent_name)
        self.logger.info("individual | %s | %s", agent_name, task)
        return [self.agents[agent_name].run(task)]

    def team(self, task):
        """Every agent gets the task, each with its own part."""
        self._check(task)
        self.logger.info("team | %s", task)
        parts = {"Codex": "Write code for", "Antigravity": "Test", "Claude": "Plan and check"}
        return [self.agents[name].run(f"{part}: {task}") for name, part in parts.items()]

    def review(self, author, task):
        """The two agents that did not write the work review it."""
        self._check(task, author)
        self.logger.info("review | author %s | %s", author, task)
        return [agent.run(f"Review {author}'s work: {task}")
                for name, agent in self.agents.items() if name != author]

    def _check(self, task, agent_name=None):
        if not task.strip():
            raise ValueError("The task is empty.")
        if agent_name is not None and agent_name not in self.agents:
            raise ValueError(f"Unknown agent: {agent_name!r}")
