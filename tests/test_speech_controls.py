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
  static rejectPhrases=false;
  constructor() { this.starts=0; this.stops=0; this.aborts=0; this._phrases=[]; this.rejectPhrases=Recognition.rejectPhrases; this.unspokenPunctuation=false; recognitions.push(this); }
  get phrases() { return this._phrases; }
  set phrases(value) { if(this.rejectPhrases)throw new Error("phrases not supported");this._phrases=value; }
  start() { this.starts++; this.onstart?.(); }
  stop() { this.stops++; }
  abort() { this.aborts++; }
}
class SpeechRecognitionPhrase { constructor(phrase,boost) { this.phrase=phrase; this.boost=boost; } }
const availableVoices=[
  {name:"Natural English Voice",lang:"en-US",voiceURI:"online-natural",localService:false},
  {name:"English India Local",lang:"en-IN",voiceURI:"local-india",localService:true},
];
const synth={speaking:false,pending:false,paused:false,handlers:{},pause(){this.paused=true;calls.push("pause");},resume(){this.paused=false;calls.push("resume");},cancel(){calls.push("cancel");},speak(utterance){spoken.push(utterance);calls.push("speak:"+utterance.text);utterance.onstart?.();},getVoices(){return availableVoices;},addEventListener(name,callback){this.handlers[name]=callback;}};
const window={speechSynthesis:synth,SpeechSynthesisUtterance,SpeechRecognition:Recognition,SpeechRecognitionPhrase};
const document={documentElement:{lang:"en"},hidden:false,handlers:{},createElement:tag=>new FakeElement(tag),addEventListener(name,callback){this.handlers[name]=callback;}};
const store=new Map();
const localStorage={getItem:key=>store.get(key)||null,setItem:(key,value)=>store.set(key,value)};
let nextCommandResult={results:["short reply"]},nextConfirmResult={status:"opened",message:"Opened VS Code."};
const fetch=async(url,options)=>{fetchCalls.push([url,options]);return{ok:true,json:async()=>url==="/api/command"?nextCommandResult:url==="/api/actions/confirm"?nextConfirmResult:url==="/api/actions/cancel"?{cancelled:true}:{cleared:true}};};
const nativeSetTimeout=setTimeout,nativeClearTimeout=clearTimeout,conversationTimers=[];
globalThis.setTimeout=(callback,delay,...args)=>{if(delay===3500){const timer={kind:"conversation",callback,args,active:true};conversationTimers.push(timer);return timer;}return nativeSetTimeout(callback,delay,...args);};
globalThis.clearTimeout=timer=>{if(timer&&timer.kind==="conversation")timer.active=false;else nativeClearTimeout(timer);};
function flushConversationSilence(){const timer=[...conversationTimers].reverse().find(item=>item.active);assert.ok(timer,"a 3.5 second silence timer should be armed");timer.active=false;timer.callback(...timer.args);}
'''

    def test_module_javascript_parses_and_chat_uses_plain_text(self):
        result = self.run_node(self.module, syntax_only=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('bubble.textContent=text', self.voice_code)
        self.assertNotIn("innerHTML", self.voice_code)
        self.assertIn('recognition.lang="en-IN"', self.voice_code)
        self.assertNotIn('id="mic"', self.html)
        self.assertIn('@media(min-width:900px){#dock{left:16px;right:auto;transform:none;', self.html)
        self.assertIn('#chat-log{height:clamp(76px,13vh,120px)}', self.html)

    def test_action_confirmation_card_posts_only_its_pending_id_after_click(self):
        checks = '''
const card=addPendingActionCard({id:"random-confirm-token",label:"VS Code"},chatGeneration,null,speechGeneration);
assert.equal(card.children[0].textContent,"Open VS Code?");
assert.equal(fetchCalls.length,0,"rendering the card must not launch or confirm anything");
await card.children[1].handlers.click();
assert.equal(fetchCalls[0][0],"/api/actions/confirm");
assert.deepEqual(JSON.parse(fetchCalls[0][1].body),{id:"random-confirm-token"});
assert.equal(card.children[0].textContent,"Opened VS Code.");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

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

    def test_orb_pulse_responds_to_word_boundaries_and_settles_at_speech_end(self):
        checks = '''
speakReply("word boundary pulse");
await new Promise(resolve=>setTimeout(resolve,100));
const utterance=spoken.at(-1),now=performance.now();
assert.equal(orbVoiceMotionActive,true);
utterance.onboundary({name:"word",charIndex:0});
assert.equal(orbVoiceBoundarySeen,true);
assert.ok(orbVoicePulse>0);
const activeLevel=updateOrbSpeechMotion(.016,now+16);
assert.ok(activeLevel>0);
utterance.onend();
assert.equal(orbVoiceMotionActive,false);
const settlingLevel=updateOrbSpeechMotion(.05,now+66);
assert.ok(settlingLevel<activeLevel,"the motion eases back to rest after speech");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_orb_uses_fallback_rhythm_and_settles_when_muted_or_stopped(self):
        checks = '''
speakReply("fallback rhythm");
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal(orbVoiceMotionActive,true);
assert.equal(orbVoiceBoundarySeen,false);
const now=performance.now(),activeLevel=updateOrbSpeechMotion(.08,now+80);
assert.ok(activeLevel>.5,"fallback beat visibly expands the orb without word boundaries");
$("#voice-mute").handlers.click();
assert.equal(orbVoiceMotionActive,false,"muting settles the orb");
const mutedLevel=updateOrbSpeechMotion(.2,now+280);
assert.ok(mutedLevel<activeLevel);
$("#voice-mute").handlers.click();
assert.equal(orbVoiceMotionActive,true,"resuming speech restarts the motion");
$("#voice-stop").handlers.click();
assert.equal(orbVoiceMotionActive,false,"stopping speech settles the orb");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("core.scale.setScalar(1+voiceMotion*.2)", self.module)
        self.assertNotIn("target=.035+orbVoicePulse", self.voice_code)
        self.assertIn("voiceMotion*(i===1?3.1:-2.4)", self.module)
        self.assertIn("orbVoiceFallbackWords=words.map", self.voice_code)
        self.assertNotIn("Math.sin(orbVoicePhase)", self.voice_code)

    def test_orb_fallback_pulses_follow_word_timing_instead_of_a_steady_beat(self):
        checks = '''
speakReply("short, much longer sentence.");
await new Promise(resolve=>setTimeout(resolve,100));
assert.equal(orbVoiceFallbackWords.length,4);
const now=performance.now();
const firstBeat=updateOrbSpeechMotion(.08,now+80);
const betweenWords=updateOrbSpeechMotion(.12,now+200);
assert.ok(betweenWords<firstBeat,"the orb relaxes between word pulses");
const secondBeat=updateOrbSpeechMotion(.016,orbVoiceFallbackWords[1]);
assert.ok(secondBeat>betweenWords,"the next word time triggers another pulse");
spoken.at(-1).onend();
assert.equal(orbVoiceFallbackWords.length,0,"speech end clears fallback beats");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_speech_ripple_moves_outer_points_and_restores_the_base_shape(self):
        checks = '''
const base=new Float32Array([1,0,0,0,1,0,-1,0,0]);
const attribute={array:base.slice(),needsUpdate:false};
const beatPhase=Math.PI*2/1.9;
applySpeechRipple(base,attribute,beatPhase,.8);
assert.equal(attribute.needsUpdate,true);
assert.ok(Math.hypot(attribute.array[0]-base[0],attribute.array[1]-base[1],attribute.array[2]-base[2])>.035,"the wavefront visibly moves outer points");
const firstDisplacement=Math.hypot(attribute.array[0]-base[0],attribute.array[1]-base[1],attribute.array[2]-base[2]);
const secondDisplacement=Math.hypot(attribute.array[3]-base[3],attribute.array[4]-base[4],attribute.array[5]-base[5]);
assert.ok(Math.abs(firstDisplacement-secondDisplacement)>.0001,"particles at the same radius do not move in lockstep");
for(let i=0;i<base.length;i++)assert.ok(Math.abs(attribute.array[i]-base[i])<.1,"the ripple stays small enough to preserve the shape");
applySpeechRipple(base,attribute,beatPhase,0);
assert.deepEqual(Array.from(attribute.array),Array.from(base),"zero motion restores the exact shape");
assert.ok(attribute.needsUpdate);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("applySpeechRipple(basePositions,geo.attributes.position", self.module)
        self.assertIn("applySpeechRipple(graphEdgeBase,graphEdges.geometry.attributes.position", self.module)

    def test_conversation_shows_live_words_waits_for_speech_and_honors_stop_phrase(self):
        checks = '''
$("#conversation").handlers.click();
assert.equal(conversationMode,true);
assert.equal(recognitions.length,1);
assert.equal(recognitions[0].starts,1);
assert.equal(recognitions[0].lang,"en-IN");
assert.equal(recognitions[0].continuous,true);
assert.equal(recognitions[0].unspokenPunctuation,true);
assert.ok(recognitions[0].phrases.some(item=>item.phrase==="VARUN"));
assert.equal(recognitions[0].maxAlternatives,1);
const first=recognitions[0];
const interim=[{transcript:"Hello Varun"}];interim.isFinal=false;
first.onresult({results:[interim]});
assert.equal($("#chat-log").children[0].textContent,"Hello Varun");
assert.equal($("#cmd").value,"Hello Varun");
const final=[{transcript:"Hello VARUN"}];final.isFinal=true;
first.onresult({results:[final]});
assert.equal(fetchCalls.filter(x=>x[0]==="/api/command").length,0,"wait for 3.5 seconds of silence");
flushConversationSilence();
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

    def test_talk_starts_when_browser_rejects_optional_context_phrases(self):
        checks = '''
Recognition.rejectPhrases=true;
$("#conversation").handlers.click();
assert.equal(conversationMode,true);
assert.equal(recognitions.length,1);
assert.equal(recognitions[0].starts,1,"optional phrases must not prevent recognition from starting");
assert.equal(activeRecognition,recognitions[0]);
assert.match($("#mic-state").textContent,/MIC ON/);
stopConversation(null);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_recognition_hints_include_recent_words_from_the_current_turn(self):
        checks = '''
const recognition=new Recognition();
configureRecognition(recognition,"The camera gesture tracking still jumps around the interface.");
const hints=recognition.phrases.map(item=>item.phrase.toLowerCase());
assert.equal(recognition.maxAlternatives,1,"keep the browser's normal single best result");
assert.ok(hints.includes("varun"));
assert.ok(hints.includes("camera"));
assert.ok(hints.includes("gesture"));
assert.ok(hints.includes("tracking"));
assert.ok(hints.length<=24,"keep contextual hints bounded");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_talk_retries_without_context_phrases_when_service_rejects_them(self):
        checks = '''
$("#conversation").handlers.click();
const first=recognitions[0];
assert.equal(first._varunPhraseHints,true);
first.onerror({error:"phrases-not-supported"});
assert.equal(conversationMode,true,"unsupported optional hints do not stop Talk");
assert.match($("#mic-state").textContent,/RETRYING WITHOUT PHRASE HINTS/);
await new Promise(resolve=>setTimeout(resolve,10));
assert.equal(recognitions.length,2,"recognition retries without optional phrases");
const retry=recognitions[1];
assert.equal(retry.starts,1);
assert.equal(retry._varunPhraseHints,false);
first.onend();
assert.equal(recognitions.length,2,"the failed recognizer end event does not start a duplicate retry");
const final=[{transcript:"Can you hear me?"}];final.isFinal=true;
retry.onresult({results:[final]});
flushConversationSilence();
assert.equal(JSON.parse(fetchCalls[0][1].body).command,"Can you hear me?");
stopConversation(null);
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_conversation_waits_for_quiet_and_new_speech_resets_the_timer(self):
        checks = '''
$("#conversation").handlers.click();
const rec=recognitions[0],first=[{transcript:"first part"}];first.isFinal=false;
rec.onresult({results:[first]});
const oldTimer=conversationTimers.at(-1);
const second=[{transcript:"first part, more words"}];second.isFinal=true;
rec.onresult({results:[second]});
assert.equal(oldTimer.active,false,"new speech resets the quiet timer");
assert.equal(fetchCalls.filter(call=>call[0]==="/api/command").length,0);
flushConversationSilence();
assert.equal(fetchCalls.filter(call=>call[0]==="/api/command").length,1);
assert.equal(JSON.parse(fetchCalls[0][1].body).command,"First part, more words.");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_spoken_transcript_cleanup_adds_clear_capitalization_and_punctuation(self):
        checks = '''
assert.equal(cleanRecognizedText("yeah can you check that"),"Yeah, can you check that?");
assert.equal(cleanRecognizedText("what I mean is the orb moves weird"),"What I mean is the orb moves weird.");
assert.equal(cleanRecognizedText("wow this looks great"),"Wow, this looks great!");
assert.equal(cleanRecognizedText("hello, VARUN?"),"Hello, VARUN?");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_user_can_correct_live_transcript_before_it_is_sent(self):
        checks = '''
$("#conversation").handlers.click();
const heard=[{transcript:"can you check the file"}];heard.isFinal=true;
recognitions[0].onresult({results:[heard]});
$("#cmd").value="Could you check the project file?";
flushConversationSilence();
assert.equal(JSON.parse(fetchCalls[0][1].body).command,"Could you check the project file?");
assert.equal($("#chat-log").children[0].textContent,"Could you check the project file?");
'''
        result = self.run_node(self.browser_harness() + self.voice_code + checks)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_conversation_restarts_early_ended_recognition_and_keeps_heard_words(self):
        checks = '''
$("#conversation").handlers.click();
const first=recognitions[0],heard=[{transcript:"keep the words"}];heard.isFinal=false;
first.onresult({results:[heard]});
first.onend();
assert.equal(conversationTurnText,"keep the words");
await new Promise(resolve=>setTimeout(resolve,300));
assert.equal(recognitions.length,2,"recognition restarts after Chrome ends it");
assert.equal(recognitions[1].continuous,true);
assert.equal($("#cmd").value,"keep the words");
const next=[{transcript:"and add this"}];next.isFinal=true;
recognitions[1].onresult({results:[next]});
flushConversationSilence();
assert.equal(JSON.parse(fetchCalls[0][1].body).command,"Keep the words and add this.");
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
assert.equal(fetchCalls.filter(call=>call[0]==="/api/command").length,0,"the command waits for silence");
flushConversationSilence();
assert.equal(fetchCalls.filter(call=>call[0]==="/api/command").length,1);
assert.equal(JSON.parse(fetchCalls[0][1].body).command,"Okay, VARUN stop listening to the music.");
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
flushConversationSilence();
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
flushConversationSilence();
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
flushConversationSilence();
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
flushConversationSilence();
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
