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
        start = cls.module.index("let chatGeneration=0,commandBusy=false,clearBusy=false,commandFromVoice=false;")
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

    def browser_harness(self):
        return '''
import assert from "node:assert/strict";
const calls = [], spoken = [], recognitions = [], fetchCalls = [];
const elements = {};
class FakeElement {
  constructor(tag="div") { this.tag=tag; this.children=[]; this.handlers={}; this.attributes={}; this._text=""; this.value=""; this.hidden=false; this.disabled=false; this.checked=false; this.parent=null; this.classes=new Set(); this.classList={toggle:(name,on)=>on?this.classes.add(name):this.classes.delete(name),add:name=>this.classes.add(name),remove:name=>this.classes.delete(name)}; }
  set textContent(value) { this._text=String(value); if(this.tag==="select") {this.children=[];this.value="";} else if(this.children.length) this.children=[]; }
  get textContent() { return this._text || this.children.map(child=>child.textContent).join(""); }
  appendChild(child) { child.parent=this; this.children.push(child); if(this.tag==="select"&&!this.value)this.value=child.value; return child; }
  addEventListener(name,callback) { this.handlers[name]=callback; }
  requestSubmit() { this.handlers.submit({preventDefault(){}}); }
  setAttribute(name,value) { this.attributes[name]=value; }
  remove() { if(this.parent)this.parent.children=this.parent.children.filter(child=>child!==this); }
  get scrollHeight() { return this.children.length*24; }
}
for (const id of ["#conversation", "#voice-mute", "#voice-stop", "#voice-picker", "#voice-preview", "#headphones-mode", "#voice-route-note", "#chat-log", "#thinking", "#cmd-form", "#cmd", "#cmd-mode", "#cmd-agent", "#clear-chat", "#mic-state", "#reply", "#send", "#scene"]) elements[id]=new FakeElement(id==="#voice-picker"?"select":"div");
elements["#cmd-mode"].value="individual"; elements["#cmd-agent"].value="Codex";
const canvas=elements["#scene"],innerWidth=1200,innerHeight=800;
function $(id) { return elements[id]; }
function toast() {}
function msg(text) { elements["#reply"].textContent=text; }
class SpeechSynthesisUtterance { constructor(text) { this.text=text; } }
class Recognition {
  constructor() { this.starts=0; this.stops=0; this.aborts=0; recognitions.push(this); }
  start() { this.starts++; this.onstart?.(); }
  stop() { this.stops++; }
  abort() { this.aborts++; }
}
const availableVoices=[
  {name:"Natural English Voice",lang:"en-US",voiceURI:"online-natural",localService:false},
  {name:"English India Local",lang:"en-IN",voiceURI:"local-india",localService:true},
];
const synth={speaking:false,pending:false,handlers:{},pause(){calls.push("pause");},resume(){calls.push("resume");},cancel(){calls.push("cancel");},speak(utterance){spoken.push(utterance);calls.push("speak:"+utterance.text);utterance.onstart?.();},getVoices(){return availableVoices;},addEventListener(name,callback){this.handlers[name]=callback;}};
const window={speechSynthesis:synth,SpeechSynthesisUtterance,SpeechRecognition:Recognition};
const document={documentElement:{lang:"en"},hidden:false,handlers:{},createElement:tag=>new FakeElement(tag),addEventListener(name,callback){this.handlers[name]=callback;}};
const store=new Map();
const localStorage={getItem:key=>store.get(key)||null,setItem:(key,value)=>store.set(key,value)};
const fetch=async(url,options)=>{fetchCalls.push([url,options]);return{ok:true,json:async()=>url==="/api/command"?{results:["short reply"]}:{cleared:true}};};
'''

    def test_module_javascript_parses_and_chat_uses_plain_text(self):
        result = self.run_node(self.module, syntax_only=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('bubble.textContent=text', self.voice_code)
        self.assertNotIn("innerHTML", self.voice_code)
        self.assertIn('recognition.lang="en-IN"', self.voice_code)
        self.assertNotIn('id="mic"', self.html)

    def test_voice_selection_is_remembered_and_online_routes_are_labelled(self):
        checks = '''
assert.equal(voices.length,2);
assert.equal($("#voice-picker").value,"Natural English Voice|en-US|online-natural");
assert.match($("#voice-picker").children[0].textContent,/ONLINE · text may be sent/);
assert.match($("#voice-route-note").textContent,/ONLINE · reply text may be sent to provider/);
assert.equal(store.get(VOICE_STORAGE_KEY),$("#voice-picker").value);
$("#voice-picker").value=voiceKey(availableVoices[1]);
$("#voice-picker").handlers.change();
populateVoices();
assert.equal($("#voice-picker").value,"English India Local|en-IN|local-india");
assert.match($("#voice-route-note").textContent,/LOCAL voice/);
$("#voice-preview").handlers.click();
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal(spoken.at(-1).text,"Hello. This is a voice preview.");
assert.equal(spoken.at(-1).voice,availableVoices[1]);
assert.equal(spoken.at(-1).rate,.94);
assert.equal(spoken.at(-1).pitch,1.04);
assert.equal($("#voice-stop").hidden,false);
$("#voice-stop").handlers.click();
assert.equal($("#voice-stop").hidden,true);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_conversation_shows_live_words_waits_for_speech_and_honors_stop_phrase(self):
        checks = '''
$("#conversation").handlers.click();
assert.equal(conversationMode,true);
assert.equal(recognitions.length,1);
assert.equal(recognitions[0].starts,1);
assert.equal(recognitions[0].lang,"en-IN");
const first=recognitions[0];
const interim=[{transcript:"Hello Varun"}];interim.isFinal=false;
first.onresult({results:[interim]});
assert.equal($("#chat-log").children[0].textContent,"Hello Varun");
assert.equal($("#cmd").value,"Hello Varun");
const final=[{transcript:"Hello VARUN"}];final.isFinal=true;
first.onresult({results:[final]});
assert.equal(first.stops,1);
assert.equal(conversationWaitingForSpeech,true);
assert.equal($("#chat-log").children.filter(x=>x.className.includes("user")).length,1);
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal($("#chat-log").children.filter(x=>x.className.includes("assistant")).length,1,JSON.stringify(fetchCalls));
assert.equal(recognitions.length,1,"must not listen while VARUN speaks");
assert.equal($("#voice-stop").hidden,false);
spoken.at(-1).onend();
assert.equal(recognitions.length,2,"listen again after speech ends");
const stop=[{transcript:"Stop listening."}];stop.isFinal=true;
recognitions[1].onresult({results:[stop]});
assert.equal(conversationMode,false);
assert.equal(recognitions[1].aborts,1);
assert.equal(fetchCalls.filter(x=>x[0]==="/api/command").length,1,"stop phrase is never sent");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_stop_phrase_handles_case_punctuation_and_filler_words_without_posting(self):
        checks = '''
const variants=["STOP LISTENING!!!","Okay, VARUN, stop listening please.","hey Varun: stop listening now"];
for(const phrase of variants){
  $("#conversation").handlers.click();
  const rec=recognitions.at(-1),result=[{transcript:phrase}];result.isFinal=true;
  rec.onresult({results:[result]});
  assert.equal(conversationMode,false,phrase);
  assert.equal(rec.aborts,1,phrase);
}
assert.equal(fetchCalls.filter(call=>call[0]==="/api/command").length,0);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_interim_stop_candidate_waits_and_final_sentence_wins(self):
        checks = '''
$("#conversation").handlers.click();
const rec=recognitions[0],interim=[{transcript:"Okay VARUN stop listening"}];interim.isFinal=false;
rec.onresult({results:[interim]});
assert.equal(conversationMode,true,"interim phrase is only a candidate");
assert.equal(fetchCalls.length,0);
const final=[{transcript:"Okay VARUN stop listening to the music"}];final.isFinal=true;
rec.onresult({results:[final]});
assert.equal(conversationMode,true,"a different final sentence overrides the interim candidate");
assert.equal(fetchCalls.filter(call=>call[0]==="/api/command").length,1);
assert.equal(JSON.parse(fetchCalls[0][1].body).command,"Okay VARUN stop listening to the music");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_interim_only_stop_phrase_stops_on_recognition_end_without_posting(self):
        checks = '''
$("#conversation").handlers.click();
const rec=recognitions[0],interim=[{transcript:"Okay, VARUN, stop listening!"}];interim.isFinal=false;
rec.onresult({results:[interim]});
assert.equal(conversationMode,true);
rec.onend();
assert.equal(conversationMode,false);
assert.equal($("#mic-state").textContent,"CONVERSATION OFF");
assert.equal(fetchCalls.filter(call=>call[0]==="/api/command").length,0);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_orb_and_escape_interrupt_speech_only_when_page_is_visible(self):
        checks = '''
speakReply("first reply");
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal(speechActive,true);
document.hidden=true;
document.handlers.keydown({key:"Escape",preventDefault(){this.prevented=true;}});
canvas.handlers.pointerdown({button:0,isPrimary:true,clientX:innerWidth/2,clientY:innerHeight/2});
canvas.handlers.pointerup({button:0,isPrimary:true,clientX:innerWidth/2,clientY:innerHeight/2});
assert.equal(speechActive,true,"hidden Escape and orb click do nothing");
assert.equal(recognitions.length,0);
document.hidden=false;
let prevented=false;
document.handlers.keydown({key:"Escape",preventDefault(){prevented=true;}});
assert.equal(prevented,true);
assert.equal(speechActive,false);
assert.equal(conversationMode,true);
assert.equal(recognitions.length,1,"Escape starts listening immediately");
stopConversation(null);
speakReply("second reply");
await new Promise(resolve=>setTimeout(resolve,100));
canvas.handlers.pointerdown({button:0,isPrimary:true,clientX:innerWidth/2,clientY:innerHeight/2});
canvas.handlers.pointerup({button:0,isPrimary:true,clientX:innerWidth/2,clientY:innerHeight/2});
assert.equal(speechActive,false);
assert.equal(conversationMode,true);
assert.equal(recognitions.length,2,"orb click starts listening immediately");
stopConversation(null);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_headphones_mode_is_off_by_default_and_barges_in_during_speech(self):
        checks = '''
assert.equal(headphonesMode,false);
assert.equal($("#headphones-mode").checked,false);
$("#conversation").handlers.click();
const first=recognitions[0],final=[{transcript:"tell me a joke"}];final.isFinal=true;first.onresult({results:[final]});
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal(speechActive,true);
assert.equal(recognitions.length,1,"default mode keeps mic off while VARUN speaks");
$("#headphones-mode").checked=true;
$("#headphones-mode").handlers.change({target:$("#headphones-mode")});
assert.equal(headphonesMode,true);
assert.equal(recognitions.length,2,"headphones mode listens during VARUN speech");
const barge=recognitions[1];
barge.onspeechstart();
assert.equal(speechActive,false,"detected user speech stops VARUN");
assert.equal(conversationMode,true);
assert.equal(activeRecognition,barge,"recognition stays active for the user's turn");
$("#conversation").handlers.click();
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mute_resumes_current_utterance_and_plays_replies_queued_while_muted(self):
        checks = '''
speakReply("first full reply");
await new Promise(resolve=>setTimeout(resolve,100));
const firstUtterance=spoken[0],cancelCount=calls.filter(item=>item==="cancel").length;
$("#voice-mute").handlers.click();
assert.equal(muted,true);
assert.equal(calls.includes("pause"),true);
assert.equal(speechActive,true);
speakReply("reply received while muted");
assert.equal(spoken.length,1);
assert.equal(pendingSpeech.length,1);
$("#voice-mute").handlers.click();
assert.equal(muted,false);
assert.equal(calls.includes("resume"),true);
await new Promise(resolve=>setTimeout(resolve,100));
assert.strictEqual(spoken[0],firstUtterance,"unmute resumes the same active utterance");
assert.deepEqual(spoken.map(item=>item.text),["first full reply","reply received while muted"]);
assert.equal(calls.filter(item=>item==="cancel").length,cancelCount);
stopSpeaking();
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mute_prevents_relistening_until_reply_finishes(self):
        checks = '''
$("#conversation").handlers.click();
const rec=recognitions[0], final=[{transcript:"Say hello"}];final.isFinal=true;rec.onresult({results:[final]});
await new Promise(resolve=>setTimeout(resolve,100));
$("#voice-mute").handlers.click();
assert.equal(muted,true);
spoken.at(-1).onend();
assert.equal(recognitions.length,1);
$("#voice-mute").handlers.click();
assert.equal(recognitions.length,2,"unmute after reply end resumes listening");
$("#conversation").handlers.click();
assert.equal(conversationMode,false);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clear_during_listening_aborts_recognition_and_clears_bubbles(self):
        checks = '''
$("#conversation").handlers.click();
const rec=recognitions[0];
assert.equal(conversationMode,true);
assert.equal(rec.starts,1);
await $("#clear-chat").handlers.click();
assert.equal(conversationMode,false);
assert.equal(rec.aborts,1);
assert.equal($("#chat-log").children.length,0);
assert.equal(fetchCalls.at(-1)[0],"/api/chat/clear");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clear_during_speech_discards_reply_and_does_not_restart_mic(self):
        checks = '''
$("#conversation").handlers.click();
const rec=recognitions[0],final=[{transcript:"say hello"}];final.isFinal=true;
rec.onresult({results:[final]});
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal(speechActive,true);
const utterance=spoken.at(-1),cancelCount=calls.filter(item=>item==="cancel").length;
await $("#clear-chat").handlers.click();
assert.equal(conversationMode,false);
assert.equal(calls.filter(item=>item==="cancel").length,cancelCount+1);
assert.equal($("#chat-log").children.length,0);
utterance.onend();
assert.equal(recognitions.length,1,"discarded speech cannot reopen the mic");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_stop_during_speech_ends_conversation_and_discards_utterance(self):
        checks = '''
$("#conversation").handlers.click();
const rec=recognitions[0],final=[{transcript:"say hello"}];final.isFinal=true;
rec.onresult({results:[final]});
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal($("#voice-stop").hidden,false);
const utterance=spoken.at(-1);
$("#voice-stop").handlers.click();
assert.equal($("#voice-stop").hidden,true);
assert.equal(conversationMode,false);
assert.equal(recognitions.length,1);
utterance.onend();
assert.equal(recognitions.length,1,"stopped speech cannot reopen the mic");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clear_removes_bubbles_and_calls_protected_history_route(self):
        checks = '''
addChatMessage("user","remember this");
addChatMessage("assistant","a reply");
assert.equal($("#chat-log").children.length,2);
await $("#clear-chat").handlers.click();
assert.equal($("#chat-log").children.length,0);
assert.equal(fetchCalls.at(-1)[0],"/api/chat/clear");
assert.equal(fetchCalls.at(-1)[1].headers["Content-Type"],"application/json");
assert.equal($("#thinking").hidden,true);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_clear_discards_reply_queued_while_muted(self):
        checks = '''
$("#voice-mute").handlers.click();
speakReply("reply waiting for unmute");
assert.equal(pendingSpeech.length,1);
await $("#clear-chat").handlers.click();
assert.equal(pendingSpeech.length,0);
$("#voice-mute").handlers.click();
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal(spoken.length,0,"Clear discards queued speech even after unmute");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_silence_timeout_and_hidden_page_stop_are_wired(self):
        self.assertIn("const CONVERSATION_SILENCE_MS=30000", self.voice_code)
        visibility_handler = self.module.split('document.addEventListener("visibilitychange"', 1)[1]
        self.assertIn('if(document.hidden)', visibility_handler)
        self.assertIn('stopConversation(', visibility_handler)
        self.assertIn('stopListening(true)', visibility_handler)
        self.assertIn('stopSpeaking()', visibility_handler)


if __name__ == "__main__":
    unittest.main()
