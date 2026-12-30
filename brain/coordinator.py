"""Sends tasks to agents. The agents are placeholders: no real AI is connected yet."""
import logging
from pathlib import Path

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


class Coordinator:
    def __init__(self):
        self.agents = {name: PlaceholderAgent(name) for name in ("Codex", "Antigravity", "Claude")}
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
