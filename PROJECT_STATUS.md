# VARUN status

## Done
- Central brain with Individual, Team and Review modes; Codex CLI connected, Antigravity and Claude remain placeholders
- Text menu and activity log in data/activity.log
- System monitoring in monitor/system_monitor.py using psutil
- V4 browser interface integrated at interface/varun_brain_v4.html
- One-click Windows launcher starts the local server and opens the interface
- Interface includes one-click Talk conversation mode, robust local stop-phrase matching, `en-IN` live transcripts, orb/Esc speech interruption, and opt-in Headphones mode; speech waits through mute and Stop appears only during playback
- Chat uses text-only user/VARUN bubbles, a thinking indicator, and a bottom composer; Clear chat clears page bubbles and the Coordinator's RAM-only history
- Browser voice picker previews and remembers a preferred voice, favors English voices, and labels local, online, or unknown routing
- Local V4 server serves only the interface page and approved API routes
- SQLite memory stored under data/varun_memory.sqlite3
- Interface command box calls brain/coordinator.py; Codex uses the standalone Codex CLI with RAM-only short-term chat, while Antigravity and Claude remain placeholders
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
- Browser-script tests cover conversation sequencing, live and final stop phrases, interim/final precedence, no-post stop commands, hidden-page interruption guards, orb/Esc interruption, Headphones mode, mute gating, Clear chat, voice choice, and the 30-second timeout; real microphone and audio output still need an interactive Chrome check

## Next
- Verify microphone permission prompts and real voice playback in Chrome on the user's laptop
- Connect Antigravity and Claude behind the Coordinator's existing interface
- Continue permission manager, emergency stop and voice work
