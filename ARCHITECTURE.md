# VARUN architecture

## Desktop foundation
main.py -> brain/coordinator.py -> Codex CLI, placeholder Antigravity and Claude agents
main.py -> monitor/system_monitor.py -> CPU, RAM and system-drive storage via psutil

## V4 local interface
Double-click `Start VARUN.bat` to locate the installed Python interpreter, start the server in a visible console, and open the local interface. The batch file uses the current user's Python registry entry (no account path is embedded) and opens an existing server instead of starting a duplicate. You can also run `python varun_v4_server.py` from the repository root. The server binds to
127.0.0.1:8765 and serves only interface/varun_brain_v4.html and these routes:

- GET /api/stats calls monitor.system_monitor.get_system_stats() and adapts its values for the interface.
- GET /api/memories reads local SQLite rows from data/varun_memory.sqlite3.
- POST /api/memories validates and stores a local memory record.
- POST /api/command validates a command and calls the selected Individual, Team or Review method on brain/coordinator.py. Codex conversation context is kept in RAM only: up to six completed exchanges and 6,000 formatted characters.
- POST /api/chat/clear clears that RAM-only Codex history. It uses the same exact Host, same-origin and JSON request checks as other POST routes.

The V4 page uses Chrome Web Speech recognition only after a user clicks Mic. It displays the transcript and sends recognized text through the existing `/api/command` route; microphone audio is handled by Chrome and is not sent to the local VARUN server. Chrome recognition may send audio to Google for transcription. Browser speech synthesis reads replies. Mute pauses the current utterance and resumes it at the same position; replies arriving while muted queue until unmuted. Stop speaking, Clear chat, and hiding the page discard queued/current speech; Clear chat and hiding the page also abort recognition.

The API checks the exact local Host, rejects cross-origin and cross-site API requests, and accepts POST bodies only as JSON. No CORS access is granted. The page is marked same-origin and cannot be framed. The static route allowlist prevents the server from serving other project files; HEAD is limited to the interface page.

The Coordinator runs Codex through the standalone `codex` executable found on PATH, falling back to `%LOCALAPPDATA%/Programs/OpenAI/Codex/bin/codex.exe`. It passes the command through stdin with `shell=False`, uses a temporary empty working directory, read-only sandboxing and `approval_policy="never"`, and permits one Codex process at a time. Each prompt identifies the assistant as VARUN, asks for friendly brief answers and honest claims, and says Codex powers it when asked. Requests time out after 120 seconds. The Codex app-bundled WindowsApps executable is deliberately ignored. Antigravity and Claude remain placeholders. Saved SQLite memories are never added to Codex prompts. Only successful replies enter short-term history; a clear-generation counter prevents a reply already in progress from restoring cleared history. Activity logs keep event metadata and message length, not chat text. The V4 server's Host, Origin, JSON and static-file protections are unchanged.\n
