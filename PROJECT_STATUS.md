# VARUN status

## Done
- Central brain with Individual, Team and Review modes; Codex CLI connected, Antigravity and Claude remain placeholders
- Text menu and activity log in data/activity.log
- System monitoring in monitor/system_monitor.py using psutil
- V4 browser interface integrated at interface/varun_brain_v4.html
- One-click Windows launcher starts the local server and opens the interface
- Interface includes user-triggered Chrome speech recognition and browser speech output controls; Mute pauses/resumes and replies received while muted queue until unmuted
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

## Next
- Test microphone permissions and voice playback in Chrome on the user's laptop
- Connect Antigravity and Claude behind the Coordinator's existing interface
- Continue permission manager, emergency stop and voice work
