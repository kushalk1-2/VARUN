import tempfile
import unittest
from pathlib import Path

from brain.action_allowlist import AllowedActions, parse_open_request


class AllowedActionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.windows = root / "Windows"
        self.local = root / "Local"
        self.program_files = root / "Program Files"
        self.windows.mkdir()
        self.local.mkdir()
        self.program_files.mkdir()
        self.calls = []
        self.now = [10.0]
        self.token_index = [0]

        def token_factory(_size):
            self.token_index[0] += 1
            return f"pending-{self.token_index[0]}"

        self.actions = AllowedActions(
            environ={
                "WINDIR": str(self.windows),
                "LOCALAPPDATA": str(self.local),
                "ProgramFiles": str(self.program_files),
            },
            which=lambda _name: None,
            popen=lambda args, **kwargs: self.calls.append(("app", args, kwargs)),
            open_url=lambda url, **kwargs: (self.calls.append(("web", url, kwargs)) or True),
            clock=lambda: self.now[0],
            token_factory=token_factory,
        )

    def tearDown(self):
        self.temp.cleanup()

    def install(self, relative):
        path = Path(self.temp.name) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        return path

    def test_open_parser_accepts_only_named_targets_and_supported_open_phrases(self):
        self.assertEqual(parse_open_request("Could you please open VS Code?"), ("vscode", "vs code"))
        self.assertEqual(parse_open_request("VARUN, go to Gmail."), ("gmail", "gmail"))
        self.assertEqual(parse_open_request("open powershell"), (None, "powershell"))
        self.assertIsNone(parse_open_request("tell me how to open VS Code"))

    def test_app_launch_waits_for_confirmation_and_uses_fixed_executable_without_shell(self):
        executable = self.install("Local/Programs/Microsoft VS Code/Code.exe")
        request = self.actions.request("open VS Code")
        self.assertEqual(request["status"], "confirm")
        self.assertEqual(request["label"], "VS Code")
        self.assertEqual(self.calls, [])

        result = self.actions.confirm(request["id"])
        self.assertEqual(result["status"], "opened")
        self.assertEqual(self.calls[0][1], [str(executable)])
        self.assertIs(self.calls[0][2]["shell"], False)
        self.assertEqual(self.actions.confirm(request["id"])["status"], "expired")

    def test_website_opens_only_fixed_url_after_one_use_confirmation(self):
        request = self.actions.request("please visit Gmail for me")
        self.assertEqual(request["label"], "Gmail")
        self.assertEqual(self.calls, [])
        self.actions.confirm(request["id"])
        self.assertEqual(self.calls[0][0:2], ("web", "https://mail.google.com/"))

    def test_cancel_and_expiry_never_open_targets(self):
        cancelled = self.actions.request("open YouTube")
        self.assertTrue(self.actions.cancel(cancelled["id"]))
        self.assertEqual(self.actions.confirm(cancelled["id"])["status"], "expired")

        expired = self.actions.request("open Google")
        self.now[0] += self.actions.PENDING_SECONDS + 1
        self.assertEqual(self.actions.confirm(expired["id"])["status"], "expired")
        self.assertEqual(self.calls, [])

    def test_unknown_or_uninstalled_targets_are_not_launched(self):
        unknown = self.actions.request("open PowerShell")
        self.assertEqual(unknown["status"], "blocked")
        missing = self.actions.request("open GitHub Desktop")
        self.assertEqual(missing["status"], "unavailable")
        self.assertIn("not installed", missing["message"])
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
