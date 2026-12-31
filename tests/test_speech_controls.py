import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HTML_PATH = Path(__file__).resolve().parents[1] / "interface" / "varun_brain_v4.html"

class SpeechControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = HTML_PATH.read_text(encoding="utf-8")
        module = re.search(r'<script type="module">(.*?)</script>', cls.html, re.S)
        if not module:
            raise AssertionError("VARUN module script was not found")
        cls.module = module.group(1)
        start = cls.module.index("let activeRecognition=null,muted=false,pendingSpeech=[];")
        end = cls.module.index("let gestureFiltered=null,zoomPrev=null", start)
        cls.voice_code = cls.module[start:end]
        cls.node = shutil.which("node")

    def run_node(self, source, syntax_only=False):
        if not self.node:
            self.skipTest("Node.js is unavailable for the browser-script checks")
        with tempfile.NamedTemporaryFile(suffix=".mjs", mode="w", encoding="utf-8", delete=False) as file:
            file.write(source)
            script_path = file.name
        try:
            command = [self.node]
            if syntax_only:
                command.append("--check")
            command.append(script_path)
            return subprocess.run(command, capture_output=True, text=True, timeout=10, shell=False)
        finally:
            Path(script_path).unlink(missing_ok=True)

    def test_module_javascript_parses(self):
        result = self.run_node(self.module, syntax_only=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mute_resumes_same_utterance_and_queues_new_replies(self):
        harness = '''
import assert from "node:assert/strict";
const calls = [];
const spoken = [];
const elements = {};
for (const id of ["#mic", "#mic-state", "#voice-mute", "#voice-stop"]) {
  elements[id] = {
    textContent: "", handlers: {}, attributes: {},
    classList: { toggle() {} },
    addEventListener(name, callback) { this.handlers[name] = callback; },
    setAttribute(name, value) { this.attributes[name] = value; },
  };
}
function $(id) { return elements[id]; }
function toast() {}
function msg() {}
class SpeechSynthesisUtterance { constructor(text) { this.text = text; } }
const synth = {
  pause() { calls.push("pause"); },
  resume() { calls.push("resume"); },
  cancel() { calls.push("cancel"); },
  speak(utterance) { spoken.push(utterance); calls.push("speak:" + utterance.text); },
};
const window = { speechSynthesis: synth, SpeechSynthesisUtterance };
const document = { documentElement: { lang: "en-US" } };
'''
        checks = '''
speakReply("first full reply");
const firstUtterance = spoken[0];
const cancelsBeforeMute = calls.filter(item => item === "cancel").length;
elements["#voice-mute"].handlers.click();
assert.equal(muted, true);
assert.equal(calls.includes("pause"), true);
speakReply("reply received while muted");
assert.equal(spoken.length, 1);
elements["#voice-mute"].handlers.click();
assert.equal(muted, false);
assert.equal(calls.includes("resume"), true);
assert.strictEqual(spoken[0], firstUtterance);
assert.deepEqual(spoken.map(item => item.text), ["first full reply", "reply received while muted"]);
assert.equal(calls.filter(item => item === "cancel").length, cancelsBeforeMute);

elements["#voice-mute"].handlers.click();
speakReply("reply to discard");
elements["#voice-stop"].handlers.click();
assert.deepEqual(pendingSpeech, []);
const spokenBeforeUnmute = spoken.length;
elements["#voice-mute"].handlers.click();
assert.equal(spoken.length, spokenBeforeUnmute);
speakReply("reply after unmute");
assert.equal(spoken.at(-1).text, "reply after unmute");
'''
        result = self.run_node(harness + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clear_and_hidden_page_discard_speech_and_listening(self):
        clear_handler = self.module.split('$("#clear-chat").addEventListener', 1)[1].split(
            "let activeRecognition", 1
        )[0]
        self.assertIn("stopListening(true)", clear_handler)
        self.assertIn("stopSpeaking()", clear_handler)
        self.assertIn('if(document.hidden){stopListening(true);stopSpeaking();', self.module)

if __name__ == "__main__":
    unittest.main()
