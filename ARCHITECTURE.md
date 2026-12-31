# VARUN architecture

## Desktop foundation
main.py -> brain/coordinator.py -> placeholder Codex, Antigravity and Claude agents
main.py -> monitor/system_monitor.py -> CPU, RAM and system-drive storage via psutil

## V4 local interface
Run python varun_v4_server.py from the repository root. The server binds to
127.0.0.1:8765 and serves only interface/varun_brain_v4.html and these routes:

- GET /api/stats calls monitor.system_monitor.get_system_stats() and adapts its values for the interface.
- GET /api/memories reads local SQLite rows from data/varun_memory.sqlite3.
- POST /api/memories validates and stores a local memory record.
- POST /api/command validates a command and calls the selected Individual, Team or Review method on brain/coordinator.py.

The API checks the exact local Host, rejects cross-origin and cross-site API requests, and accepts POST bodies only as JSON. No CORS access is granted. The page is marked same-origin and cannot be framed. The static route allowlist prevents the server from serving other project files; HEAD is limited to the interface page.

The Coordinator still uses placeholder agents. The command box does not call external AI services.