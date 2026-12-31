# VARUN status

## Done
- Central brain with Individual, Team and Review modes; Codex CLI connected, Antigravity and Claude remain placeholders
- Text menu and activity log in data/activity.log
- System monitoring in monitor/system_monitor.py using psutil
- V4 browser interface integrated at interface/varun_brain_v4.html
- One-click Windows launcher starts the local server and opens the interface
- Interface includes one-click Talk conversation mode with continuous `en-IN` recognition, preserved transcripts across Chrome restarts, a 3.5-second quiet-to-send delay, editable transcript in the composer, feature-detected punctuation/context bias (including bounded hints from words already heard in the current turn), and a 30-second no-speech stop; robust local stop-phrase matching, orb/Esc speech interruption, and opt-in Headphones mode remain available
- Chat uses text-only user/VARUN bubbles, a thinking indicator, and a bottom composer; Clear chat clears page bubbles and the Coordinator's RAM-only history
- Browser voice picker previews and remembers a preferred voice, favors English voices, and labels local, online, or unknown routing
- Desktop chat dock stays beside the orb and neural scene. The centre orb and outer neural particles ripple and swirl on speech word events, with a word-timed fallback instead of a steady pulse; saved-memory particles and links follow matching motion, then return to stored positions so Memory Brain stays recognizable
- Voice replies use a stronger prompt to answer directly with helpful detail and interpret likely speech-recognition errors with conversation context
- Local V4 server serves only the interface page and approved API routes
- SQLite memory stored under data/varun_memory.sqlite3
- Interface command box calls brain/coordinator.py; Codex uses the standalone Codex CLI with RAM-only short-term chat, while Antigravity and Claude remain placeholders
- Direct typed or voice requests to open one of the fixed app/site entries show a Confirm/Cancel card. Confirm uses a short-lived one-use server token; unlisted targets are blocked, unavailable apps are reported, and coordinator reply text cannot trigger launches
- Codex requests now set reasoning effort to Medium while retaining the read-only sandbox, approval policy, empty temporary working directory, stdin-only prompt and `shell=False`
- Memory Brain particle shape uses two lobes and procedural surface folds

## Verified
- Wrong Host and Origin requests are rejected for memory reads/writes and command posts
- Non-JSON command posts are rejected
- Project files are not served through the V4 server; non-page HEAD requests are rejected
- Root URL serves the V4 page
- Integrated HTML JavaScript parses and the brain particle generator returns finite bilateral points
- Standalone Codex CLI launches with shell=False and returns a live reply through Coordinator.individual
- Chat history is limited to six exchanges and 6,000 characters, clears on server restart or Clear chat, and excludes saved SQLite memories
- Clear chat uses the existing Host, Origin and JSON protections
- App/site action confirmation and cancellation endpoints use the same Host, Origin and JSON protections; action requests cannot launch until a valid confirmation token is used
- Tests cover fixed app/site targets, one-use confirmation, cancellation/expiry, no-shell app launch, action-route protections, rejection of unlisted targets, Codex-output isolation, Medium effort, desktop chat layout, continuous recognition, transcript retention/correction, punctuation cleanup, conversation sequencing, speech controls, and speech-synced orb/particle motion; actual microphone/audio and confirmed Windows launches still need interactive checks
- Optional phrase and punctuation settings are guarded; if the speech service rejects contextual phrases at start with `phrases-not-supported`, Talk retries the same session without those hints

## Next
- Verify microphone permission prompts and real voice playback in Chrome on the user's laptop
- Connect Antigravity and Claude behind the Coordinator's existing interface
- Continue permission manager, emergency stop and voice work
