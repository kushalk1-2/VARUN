"""Local-only VARUN V4 web bridge.

Serves the allowlisted interface, telemetry, local SQLite memory, and the
Coordinator's in-RAM short-term chat. It never exposes arbitrary project files.
"""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from brain.action_allowlist import AllowedActions
from brain import Coordinator
from monitor.system_monitor import get_system_stats

ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "interface"
PAGE_NAME = "varun_brain_v4.html"
DB_PATH = ROOT / "data" / "varun_memory.sqlite3"
HOST = "127.0.0.1"
PORT = int(os.environ.get("VARUN_PORT", "8765"))
EXPECTED_HOST = f"{HOST}:{PORT}"
EXPECTED_ORIGIN = f"http://{EXPECTED_HOST}"
MAX_BODY_BYTES = 8192
AGENTS = ("Codex", "Antigravity", "Claude")
MEMORY_KINDS = ("detail", "file", "task")

coordinator = Coordinator()
allowed_actions = AllowedActions()


def log_action_event(event, status, label=""):
    logger = getattr(coordinator, "logger", None)
    if logger:
        logger.info("local_action event=%s status=%s label=%s", event, status, label)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        super().end_headers()

    def _host_ok(self):
        return self.headers.get("Host", "").lower() == EXPECTED_HOST

    def _api_request_ok(self, require_origin=False):
        if not self._host_ok():
            return False
        origin = self.headers.get("Origin")
        if require_origin and origin != EXPECTED_ORIGIN:
            return False
        if origin is not None and origin != EXPECTED_ORIGIN:
            return False
        fetch_site = self.headers.get("Sec-Fetch-Site")
        if fetch_site and fetch_site.lower() not in ("same-origin", "none"):
            return False
        if self.headers.get("Sec-Fetch-Mode", "").lower() == "navigate":
            return False
        if self.headers.get("Sec-Fetch-Dest", "").lower() == "document":
            return False
        return True

    def _send_json(self, status, value):
        payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _read_json(self):
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise ValueError("Content-Type must be application/json.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("Invalid Content-Length.") from error
        if length < 1:
            raise ValueError("JSON request body is empty.")
        if length > MAX_BODY_BYTES:
            raise OverflowError("Request body is too large.")
        try:
            value = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("Request body must contain valid JSON.") from error
        if not isinstance(value, dict):
            raise ValueError("JSON body must be an object.")
        return value

    def _all_memories(self):
        with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
            rows = db.execute(
                "SELECT id,title,kind,summary,tags,importance,created_at "
                "FROM memories ORDER BY id"
            ).fetchall()
        return [
            {
                "id": row[0],
                "title": row[1],
                "kind": row[2],
                "summary": row[3],
                "tags": json.loads(row[4]),
                "importance": row[5],
                "created_at": row[6],
            }
            for row in rows
        ]

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self._host_ok():
            self.send_error(403, "Host is not allowed.")
            return

        if path in ("/", f"/{PAGE_NAME}"):
            self.path = f"/{PAGE_NAME}"
            return super().do_GET()

        if path.startswith("/api/") and not self._api_request_ok():
            self._send_json(403, {"error": "Request origin or fetch site is not allowed."})
            return

        if path == "/api/stats":
            try:
                stats = get_system_stats()
                disk_path = stats["disk_path"]
                disk_total = float(stats["disk_total_gb"])
                disk_used = float(stats["disk_used_gb"])
                disk_label = os.path.splitdrive(disk_path)[0] or disk_path
                self._send_json(200, {
                    "cpu_percent": stats["cpu_percent"],
                    "ram_used_gb": stats["ram_used_gb"],
                    "ram_total_gb": stats["ram_total_gb"],
                    "ram_percent": stats["ram_percent"],
                    "disk_label": disk_label,
                    "disk_free_gb": round(max(0.0, disk_total - disk_used), 2),
                    "disk_total_gb": disk_total,
                    "disk_percent": stats["disk_percent"],
                })
            except Exception as error:
                self._send_json(500, {"error": str(error)})
            return

        if path == "/api/memories":
            try:
                self._send_json(200, {"items": self._all_memories()})
            except Exception as error:
                self._send_json(500, {"error": str(error)})
            return

        self.send_error(404, "Not found.")

    def do_HEAD(self):
        path = urlsplit(self.path).path
        if not self._host_ok():
            self.send_error(403, "Host is not allowed.")
            return
        if path not in ("/", f"/{PAGE_NAME}"):
            self.send_error(405, "HEAD is allowed only for the interface page.")
            return
        self.path = f"/{PAGE_NAME}"
        return super().do_HEAD()

    def do_POST(self):
        path = urlsplit(self.path).path
        if not self._host_ok():
            self._send_json(403, {"error": "Host is not allowed."})
            return
        if path not in ("/api/memories", "/api/command", "/api/chat/clear",
                        "/api/actions/confirm", "/api/actions/cancel"):
            self.send_error(404, "Not found.")
            return
        if not self._api_request_ok(require_origin=True):
            self._send_json(403, {"error": "Origin or fetch site is not allowed."})
            return
        try:
            data = self._read_json()
        except OverflowError as error:
            self._send_json(413, {"error": str(error)})
            return
        except ValueError as error:
            self._send_json(415, {"error": str(error)})
            return

        if path == "/api/memories":
            self._post_memory(data)
        elif path == "/api/command":
            self._post_command(data)
        elif path == "/api/actions/confirm":
            self._post_action_confirm(data)
        elif path == "/api/actions/cancel":
            self._post_action_cancel(data)
        else:
            self._post_clear_chat()

    def _post_memory(self, data):
        title = data.get("title")
        kind = data.get("kind")
        summary = data.get("summary", "")
        tags = data.get("tags", [])
        importance = data.get("importance", 3)
        if not isinstance(title, str) or not title.strip() or len(title) > 120:
            self._send_json(400, {"error": "Title must be 1 to 120 characters."})
            return
        if kind not in MEMORY_KINDS:
            self._send_json(400, {"error": "Memory kind is invalid."})
            return
        if not isinstance(summary, str) or len(summary) > 1200:
            self._send_json(400, {"error": "Summary must be at most 1200 characters."})
            return
        if not isinstance(tags, list) or len(tags) > 30:
            self._send_json(400, {"error": "Tags must be a short list."})
            return
        if isinstance(importance, bool) or not isinstance(importance, int):
            self._send_json(400, {"error": "Importance must be an integer."})
            return
        tags = list(dict.fromkeys(
            tag.strip().lower()[:32]
            for tag in tags
            if isinstance(tag, str) and tag.strip()
        ))[:12]
        importance = max(1, min(5, importance))
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

        try:
            with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
                with db:
                    count = db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
                    if count >= 500:
                        self._send_json(409, {"error": "Memory limit reached."})
                        return
                    db.execute(
                        "INSERT INTO memories(title,kind,summary,tags,importance,created_at) "
                        "VALUES(?,?,?,?,?,?)",
                        (title.strip(), kind, summary.strip(), json.dumps(tags),
                         importance, created_at),
                    )
            self._send_json(201, {"items": self._all_memories()})
        except Exception as error:
            self._send_json(500, {"error": str(error)})

    def _post_clear_chat(self):
        coordinator.clear_chat()
        allowed_actions.clear_pending()
        self._send_json(200, {"cleared": True})

    def _post_action_confirm(self, data):
        result = allowed_actions.confirm(data.get("id"))
        log_action_event("confirm", result["status"])
        status = 200 if result["status"] == "opened" else 400
        self._send_json(status, result)

    def _post_action_cancel(self, data):
        cancelled = allowed_actions.cancel(data.get("id"))
        log_action_event("cancel", "cancelled" if cancelled else "expired")
        self._send_json(200, {"cancelled": cancelled})

    def _post_command(self, data):
        command = data.get("command")
        mode = data.get("mode", "individual")
        agent = data.get("agent", "Codex")
        if not isinstance(command, str) or not command.strip() or len(command) > 2000:
            self._send_json(400, {"error": "Command must be 1 to 2000 characters."})
            return
        action = allowed_actions.request(command.strip())
        if action is not None:
            log_action_event("request", action["status"], action.get("label", ""))
            if action["status"] == "confirm":
                self._send_json(200, {
                    "mode": "local-action",
                    "results": [f"Ready to open {action['label']}. Confirm to continue."],
                    "action": {"id": action["id"], "label": action["label"]},
                })
            else:
                self._send_json(200, {"mode": "local-action", "results": [action["message"]]})
            return
        if mode not in ("individual", "team", "review"):
            self._send_json(400, {"error": "Command mode is invalid."})
            return
        if agent not in AGENTS:
            self._send_json(400, {"error": "Agent name is invalid."})
            return
        try:
            if mode == "individual":
                results = coordinator.individual(agent, command.strip())
            elif mode == "team":
                results = coordinator.team(command.strip())
            else:
                results = coordinator.review(agent, command.strip())
            self._send_json(200, {"mode": mode, "results": results})
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
        except Exception as error:
            self._send_json(500, {"error": str(error)})

    def log_message(self, *_args):
        pass


def initialize_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS memories("
                "id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL, "
                "summary TEXT NOT NULL, tags TEXT NOT NULL, importance INTEGER NOT NULL, "
                "created_at TEXT NOT NULL)"
            )


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("This bridge is intended for Windows 11.")
    initialize_database()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"VARUN interface: {EXPECTED_ORIGIN}/")
    print(f"SQLite memory: {DB_PATH}")
    print("Local-only server. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping VARUN local bridge.")
    finally:
        server.server_close()
