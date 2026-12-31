"""Fixed, confirmation-gated Windows app and website actions for VARUN."""

from __future__ import annotations

import os
import re
import secrets
import shutil
import subprocess
import time
import webbrowser
from pathlib import Path


WEBSITES = {
    "youtube": ("YouTube", "https://www.youtube.com/"),
    "google": ("Google", "https://www.google.com/"),
    "github": ("GitHub", "https://github.com/"),
    "gmail": ("Gmail", "https://mail.google.com/"),
    "chatgpt": ("ChatGPT", "https://chatgpt.com/"),
    "claude": ("Claude", "https://claude.ai/"),
}

APP_LABELS = {
    "vscode": "VS Code",
    "notepad": "Notepad",
    "calculator": "Calculator",
    "explorer": "File Explorer",
    "github-desktop": "GitHub Desktop",
}

ALIASES = {
    "vs code": "vscode",
    "visual studio code": "vscode",
    "notepad": "notepad",
    "calculator": "calculator",
    "calc": "calculator",
    "file explorer": "explorer",
    "explorer": "explorer",
    "github desktop": "github-desktop",
    **{key: key for key in WEBSITES},
}

_OPEN_PATTERN = re.compile(
    r"^(?:please\s+)?(?:(?:can|could|would)\s+you\s+)?(?:please\s+)?"
    r"(?:hey\s+)?(?:(?:varun|warren)[,]?\s*)?"
    r"(?:open|launch|start|go\s+to|visit)\s+(.+?)\s*$",
    re.IGNORECASE,
)


def parse_open_request(text: str):
    """Return ``(action_id, target_text)`` for open intents, else ``None``."""
    normalized = " ".join(str(text or "").strip().split())
    match = _OPEN_PATTERN.fullmatch(normalized)
    if not match:
        return None
    target = re.sub(r"[\s.,!?;:]+$", "", match.group(1)).strip().lower()
    target = re.sub(r"\s+(?:for me|please|now)$", "", target).strip()
    return ALIASES.get(target), target


class AllowedActions:
    """Resolve allowlisted targets and require a short-lived token to launch."""

    PENDING_SECONDS = 60

    def __init__(self, environ=None, which=None, popen=None, open_url=None,
                 clock=None, token_factory=None):
        self.environ = dict(os.environ if environ is None else environ)
        self.which = shutil.which if which is None else which
        self.popen = subprocess.Popen if popen is None else popen
        self.open_url = webbrowser.open if open_url is None else open_url
        self.clock = time.monotonic if clock is None else clock
        self.token_factory = secrets.token_urlsafe if token_factory is None else token_factory
        self._pending = {}

    @staticmethod
    def _existing(candidates):
        for candidate in candidates:
            if candidate and Path(candidate).is_file():
                return str(Path(candidate))
        return None

    def _app_path(self, action_id):
        windir = self.environ.get("WINDIR", r"C:\Windows")
        local = self.environ.get("LOCALAPPDATA", "")
        program_files = self.environ.get("ProgramFiles", r"C:\Program Files")
        if action_id == "notepad":
            return self._existing([Path(windir) / "System32" / "notepad.exe"])
        if action_id == "calculator":
            return self._existing([Path(windir) / "System32" / "calc.exe"])
        if action_id == "explorer":
            return self._existing([Path(windir) / "explorer.exe"])
        if action_id == "vscode":
            code_command = self.which("code")
            from_path = []
            if code_command:
                command_path = Path(code_command)
                if command_path.suffix.lower() in (".cmd", ".bat"):
                    from_path.append(command_path.parent.parent / "Code.exe")
                else:
                    from_path.append(command_path)
            return self._existing(from_path + [
                Path(local) / "Programs" / "Microsoft VS Code" / "Code.exe",
                Path(program_files) / "Microsoft VS Code" / "Code.exe",
            ])
        if action_id == "github-desktop":
            executable = self.which("GitHubDesktop.exe")
            return self._existing([
                executable,
                Path(local) / "GitHubDesktop" / "GitHubDesktop.exe",
                Path(local) / "Programs" / "GitHub Desktop" / "GitHubDesktop.exe",
                Path(program_files) / "GitHub Desktop" / "GitHubDesktop.exe",
            ])
        return None

    def _display_name(self, action_id):
        if action_id in WEBSITES:
            return WEBSITES[action_id][0]
        return APP_LABELS.get(action_id, "")

    def request(self, text):
        """Create a pending action from a direct user command; never launch here."""
        parsed = parse_open_request(text)
        if parsed is None:
            return None
        action_id, target = parsed
        if action_id is None:
            return {"status": "blocked", "message": f"{target[:60]} is not on VARUN's allowed open list."}
        label = self._display_name(action_id)
        if action_id not in WEBSITES and not self._app_path(action_id):
            return {"status": "unavailable", "message": f"{label} is not installed, so I can't open it."}

        token = self.token_factory(24)
        self._pending[token] = (action_id, self.clock() + self.PENDING_SECONDS)
        return {"status": "confirm", "id": token, "label": label}

    def cancel(self, token):
        if not isinstance(token, str) or len(token) > 128:
            return False
        return self._pending.pop(token, None) is not None

    def clear_pending(self):
        self._pending.clear()

    def confirm(self, token):
        """Consume one pending token, recheck target, and launch without a shell."""
        if not isinstance(token, str) or not token or len(token) > 128:
            return {"status": "invalid", "message": "That confirmation is invalid or expired."}
        pending = self._pending.pop(token, None)
        if pending is None or pending[1] < self.clock():
            return {"status": "expired", "message": "That confirmation expired. Ask VARUN again."}
        action_id = pending[0]
        label = self._display_name(action_id)
        try:
            if action_id in WEBSITES:
                if not self.open_url(WEBSITES[action_id][1], new=2, autoraise=True):
                    return {"status": "failed", "message": f"Windows couldn't open {label}."}
            else:
                executable = self._app_path(action_id)
                if not executable:
                    return {"status": "unavailable", "message": f"{label} is no longer installed."}
                self.popen([executable], shell=False)
        except OSError:
            return {"status": "failed", "message": f"Windows couldn't open {label}."}
        return {"status": "opened", "message": f"Opened {label}."}
