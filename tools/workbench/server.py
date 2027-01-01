"""Local HTTP server for the Tanks workbench.

Only loopback is bound by default.  Tool commands are allow-listed and passed
as argument arrays, never through a shell.
"""
from __future__ import annotations

import argparse
import json
import math
import mimetypes
import os
import shlex
import subprocess
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import core


def param(name: str, label: str, kind: str = "number", default=None, **extra) -> dict:
    return {"name": name, "label": label, "type": kind, "default": default, **extra}


def program() -> float:
    """When the newest file of the program was written."""
    return max(p.stat().st_mtime for p in Path(__file__).parent.glob("*.py"))


STARTED_WITH = program()

# What is noted in the log, whether it worked or was refused.
NOTED = {"/api/save": "tanks", "/api/tree": "tree", "/api/undo": "take back", "/api/tank/": "size", "/api/map/": "map", "/api/document/": "document"}

# The match that "Play it" starts: a full battle that begins and ends quickly.
PLAY_RULES = ["--team", "15", "--countdown", "5", "--capture", "30"]

MOST_BATTLES = 250  # On each map.

TOOLS = [
    {
        "id": "play", "name": "Play", "category": "simulation", "description": "Start the game: in a battle with this tank, or in its menu without one.",
        "params": [param("tank", "Tank id", "text", "")],
    },
    {
        "id": "arena", "name": "Bot arena", "category": "simulation",
        "description": "Fight bots on every map with the real tanks. New battles are appended to records/arena.jsonl.",
        "warning": "Writes battle records; use Records to analyse them afterwards.",
        "params": [
            param("count", "Battles per map", default=1, min=1, max=MOST_BATTLES),
            param("tier", "Tier (0 = random)", default=0, min=0, max=10),
            param("skill", "Bot skill", "select", "normal", options=[["easy", "Easy"], ["normal", "Normal"], ["hard", "Hard"]]),
            param("mixed", "Mixed tiers and rosters", "boolean", False),
            param("release", "Optimised Rust build", "boolean", False),
        ],
    },
    {
        "id": "coverage", "name": "Armour coverage sweep", "category": "simulation",
        "description": "Find the incoming-fire angle that stops or bounces the reference gun most often.",
        "params": [
            param("step", "Angle step (degrees)", default=15, min=1, max=45),
            param("filter", "Tank id contains (optional)", "text", ""),
            param("release", "Optimised Rust build", "boolean", False),
        ],
    },
    {
        "id": "plates", "name": "Plate penetration report", "category": "simulation",
        "description": "Measure the share of the usual tier gun that pierces each tank from front, aslant and side.",
        "params": [param("release", "Optimised Rust build", "boolean", False)],
    },
    {
        "id": "balance-check", "name": "Check balance calculations", "category": "tools",
        "description": "Run tools/balance.py --check without writing stats or documentation.",
        "params": [],
    },
    {
        "id": "balance-write", "name": "Recalculate tank stats", "category": "tools",
        "description": "Run the balance rules and rewrite every assets/tanks/*.stats.json file.",
        "warning": "Writes all tank stats files. Backups are not made by this existing tool; save or commit your work first.",
        "destructive": True, "params": [],
    },
    {
        "id": "balance-doc", "name": "Recalculate stats and guideline tables", "category": "tools",
        "description": "Refresh tank stats and the generated tables in docs/tank-guidelines.md.",
        "warning": "Writes all tank stats files and the guideline document.",
        "destructive": True, "params": [],
    },
    {
        "id": "asset-check", "name": "Validate tank assets", "category": "tools",
        "description": "Run the Sprocket model/JSON/armour consistency checks.",
        "params": [param("filter", "Tank id contains (optional)", "text", "")],
    },
    {
        "id": "map-check", "name": "Validate maps", "category": "tools",
        "description": "Check spawns, routes, collision, sight and fairness for one map or all maps.",
        "params": [param("map", "Map id (blank = all)", "text", "")],
    },
    {
        "id": "map-build", "name": "Rebuild map assets", "category": "tools",
        "description": "Run the map generator, optionally followed by its validation checks.",
        "warning": "Regenerates map JSON, height/ground files and index.json.",
        "destructive": True,
        "params": [param("map", "Map id (blank = all)", "text", ""), param("check", "Run checks afterwards", "boolean", True)],
    },
    {
        "id": "website-build", "name": "Refresh website data", "category": "tools",
        "description": "Regenerate website/tanks.json, armour data and maps.json from the current assets.",
        "warning": "Writes generated files in website/.",
        "destructive": True, "params": [],
    },
    {
        "id": "thumbs", "name": "Render tank thumbnails", "category": "tools",
        "description": "Render missing thumbnails, or pass a tank id to render just that picture.",
        "warning": "Writes WebP pictures under assets/tanks/thumbs/. Requires the renderer's Python packages.",
        "destructive": True, "params": [param("filter", "missing, a tank id, or blank for all", "text", "missing")],
    },
    {
        "id": "export", "name": "Export a Sprocket tank", "category": "tools",
        "description": "Run the existing Sprocket exporter for one tank id.",
        "warning": "Reads Sprocket faction files and overwrites the tank GLB/JSON. A tank id is required.",
        "destructive": True, "params": [param("filter", "Tank id", "text", "", required=True)],
    },
    {
        "id": "cargo-test", "name": "Run Rust tests", "category": "tools",
        "description": "Run the complete Rust workspace test suite.",
        "params": [],
    },
]


def tool_spec(tool_id: str) -> dict:
    for tool in TOOLS:
        if tool["id"] == tool_id:
            return tool
    raise core.WorkbenchError(f"Unknown tool: {tool_id}", 404)


def number(params: dict, name: str, default, minimum: float, maximum: float, integer: bool = False):
    value = params.get(name, default)
    if isinstance(value, bool):
        raise core.WorkbenchError(f"{name} must be a number")
    try:
        value = float(value)
    except (TypeError, ValueError) as exc:
        raise core.WorkbenchError(f"{name} must be a number") from exc
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise core.WorkbenchError(f"{name} must be between {minimum} and {maximum}")
    if integer:
        if value != int(value):
            raise core.WorkbenchError(f"{name} must be a whole number")
        return int(value)
    return value


def boolean(params: dict, name: str, default: bool = False) -> bool:
    value = params.get(name, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in ("1", "true", "yes", "on")
    return bool(value)


def text(params: dict, name: str, default: str = "", required: bool = False) -> str:
    value = str(params.get(name, default) or "").strip()
    if required and not value:
        raise core.WorkbenchError(f"{name} is required")
    if len(value) > 120 or "\x00" in value:
        raise core.WorkbenchError(f"{name} is too long or invalid")
    return value


def choice(params: dict, name: str, default: str, choices: list[str]) -> str:
    value = str(params.get(name, default))
    if value not in choices:
        raise core.WorkbenchError(f"{name} must be one of: {', '.join(choices)}")
    return value


def cargo_example(example: str, params: dict) -> list[str]:
    command = ["cargo", "run"]
    if boolean(params, "release"):
        command.append("--release")
    return command + ["-p", "tanks-sim", "--example", example, "--"]


def build_command(tool_id: str, params: dict) -> list[str]:
    if not isinstance(params, dict):
        raise core.WorkbenchError("Tool parameters must be an object")
    if tool_id == "play":
        if not text(params, "tank"):
            return ["cargo", "run"]
        tank = core.checked_tank_id(text(params, "tank"))
        return ["cargo", "run", "--", "--host", "--now", "--tier", str(core.brief(tank)["tier"]), "--tank", tank, *PLAY_RULES]
    if tool_id == "arena":
        count = number(params, "count", 1, 1, MOST_BATTLES, integer=True)
        tier = number(params, "tier", 0, 0, 10, integer=True)
        skill = choice(params, "skill", "normal", ["easy", "normal", "hard"])
        command = cargo_example("arena", params) + [str(count), str(tier), skill]
        if boolean(params, "mixed"):
            command.append("mixed")
        return command
    if tool_id == "coverage":
        step = number(params, "step", 15, 1, 45)
        command = cargo_example("coverage", params) + ["--step", f"{step:g}"]
        filter_ = text(params, "filter")
        if filter_:
            command.append(filter_)
        return command
    if tool_id == "plates":
        return cargo_example("plates", params)
    if tool_id == "balance-check":
        return [sys.executable, "tools/balance.py", "--check"]
    if tool_id == "balance-write":
        return [sys.executable, "tools/balance.py"]
    if tool_id == "balance-doc":
        return [sys.executable, "tools/balance.py", "--doc"]
    if tool_id == "asset-check":
        command = [sys.executable, "tools/sprocket/check.py"]
        filter_ = text(params, "filter")
        return command + ([filter_] if filter_ else [])
    if tool_id == "map-check":
        map_id = text(params, "map")
        if map_id:
            core.checked_map_id(map_id)
        return [sys.executable, "tools/maps/check.py"] + ([map_id] if map_id else [])
    if tool_id == "map-build":
        map_id = text(params, "map")
        if map_id:
            core.checked_map_id(map_id)
        command = [sys.executable, "tools/maps/build.py"]
        if boolean(params, "check", True):
            command.append("--check")
        return command + ([map_id] if map_id else [])
    if tool_id == "website-build":
        return [sys.executable, "website/build.py"]
    if tool_id == "thumbs":
        filter_ = text(params, "filter", "missing")
        return [sys.executable, "tools/sprocket/thumbs.py"] + ([filter_] if filter_ else [])
    if tool_id == "export":
        filter_ = text(params, "filter", required=True)
        core.require_id(filter_)
        return [sys.executable, "tools/sprocket/export.py", filter_]
    if tool_id == "cargo-test":
        return ["cargo", "test", "--workspace"]
    raise core.WorkbenchError(f"Unknown tool: {tool_id}", 404)


class JobManager:
    def __init__(self):
        self.jobs: dict[str, dict] = {}
        self.lock = threading.RLock()

    def start(self, tool_id: str, params: dict) -> dict:
        if not isinstance(params, dict):
            raise core.WorkbenchError("Tool parameters must be an object")
        spec = tool_spec(tool_id)
        if spec.get("destructive") and not boolean(params, "confirm", False):
            raise core.WorkbenchError("This tool writes project files; confirm the run in the UI", 409)
        command = build_command(tool_id, params)
        job_id = uuid.uuid4().hex[:10]
        job = {
            "id": job_id, "tool": tool_id, "name": spec["name"], "command": command,
            "status": "running", "output": "", "returncode": None,
            "started": time.time(), "process": None, "before": core.arena_lines(),
            "expected": int(params.get("count", 1)) * len(core.map_ids()) if tool_id == "arena" else 0,
        }
        environment = os.environ.copy()
        environment["PYTHONUNBUFFERED"] = "1"
        try:
            process = subprocess.Popen(
                command, cwd=core.ROOT, env=environment, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
        except OSError as exc:
            raise core.WorkbenchError(f"Could not start {tool_id}: {exc}") from exc
        job["process"] = process
        with self.lock:
            self.jobs[job_id] = job
        threading.Thread(target=self._read, args=(job,), daemon=True).start()
        return self.public(job)

    def _read(self, job: dict) -> None:
        process = job["process"]
        try:
            for line in process.stdout:
                with self.lock:
                    job["output"] = (job["output"] + line)[-160000:]
            returncode = process.wait()
            with self.lock:
                # Archiving the records later must not change the count.
                job["fought"] = self.fought(job)
                job["returncode"] = returncode
                job["status"] = "stopped" if job["status"] == "stopping" else "finished" if returncode == 0 else "failed"
        except Exception as exc:
            with self.lock:
                job["output"] += f"\nWorkbench job reader: {exc}\n"
                job["status"] = "failed"
                job["returncode"] = -1
        finally:
            if process.stdout:
                process.stdout.close()

    @staticmethod
    def fought(job: dict) -> int:
        """Battles fought so far, for a bar that moves."""
        if "fought" in job:
            return job["fought"]
        return max(0, min(core.arena_lines() - job["before"], job["expected"])) if job["expected"] else 0

    @staticmethod
    def public(job: dict) -> dict:
        return {
            "id": job["id"], "tool": job["tool"], "name": job["name"],
            "command": shlex.join(job["command"]), "status": job["status"],
            "output": job["output"], "returncode": job["returncode"], "started": job["started"], "expected": job["expected"],
            "done": JobManager.fought(job),
        }

    def get(self, job_id: str) -> dict:
        with self.lock:
            if job_id not in self.jobs:
                raise core.WorkbenchError("Job not found", 404)
            return self.public(self.jobs[job_id])

    def list(self) -> list[dict]:
        with self.lock:
            return [self.public(job) for job in sorted(self.jobs.values(), key=lambda j: j["started"], reverse=True)]

    def stop(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                raise core.WorkbenchError("Job not found", 404)
            process = job["process"]
            if process and process.poll() is None:
                job["status"] = "stopping"
                self.end(process)
            return self.public(job)

    def stop_all(self) -> None:
        with self.lock:
            jobs = list(self.jobs.values())
        for job in jobs:
            process = job["process"]
            # The game goes on when the workbench is closed.
            if process and process.poll() is None and job["tool"] != "play":
                self.end(process)

    def none_writing(self) -> None:
        """A save while all tanks are being written would be lost."""
        with self.lock:
            busy = [j["name"] for j in self.jobs.values() if j["status"] in ("running", "stopping") and j["tool"] in ("balance-doc", "export")]
        if busy:
            raise core.WorkbenchError(f"{busy[0]} is still running. Save when it is done; your changes stay here.", 409)

    def none_fighting(self) -> None:
        """Its battles would be split between the archive and a new file."""
        with self.lock:
            if any(j["tool"] == "arena" and j["status"] in ("running", "stopping") for j in self.jobs.values()):
                raise core.WorkbenchError("Bots are still fighting. Archive when they are done.", 409)

    @staticmethod
    def end(process) -> None:
        """Ends a program and what it started: cargo runs the arena as its child."""
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
        else:
            process.terminate()


class WorkbenchServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler):
        super().__init__(address, handler)
        self.jobs = JobManager()


class Handler(BaseHTTPRequestHandler):
    server_version = "TanksWorkbench/1.0"
    sent = None

    def log_message(self, format, *args):
        # Keep the terminal useful when a simulation is printing at the same time.
        if self.path.startswith("/api/"):
            super().log_message(format, *args)

    def send_bytes(self, data: bytes, content_type: str, status: int = 200, download: str | None = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        try:
            self.end_headers()
            self.wfile.write(data)
        except ConnectionError:
            # The browser left before the answer came, as on a quick reload.
            self.close_connection = True

    def note(self, data, status: int) -> None:
        """A save that is refused must not be lost: the log keeps what the page sent."""
        about = next((k for p, k in NOTED.items() if self.command == "POST" and unquote(self.path).startswith(p)), None)
        if about is None:
            return
        try:
            if self.sent is None:
                self.body()
            sent = self.sent or {}
            core.log("saved" if status < 400 else f"refused: {data.get('error')}", about, sent.get("tree") or sent.get("changes") or sent)
        except (OSError, core.WorkbenchError) as exc:
            print(f"Not in the log: {exc}", file=sys.stderr)

    def send_json(self, data, status: int = 200):
        self.note(data, status)
        payload = json.dumps(core.clean_json(data), ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_bytes(payload, "application/json; charset=utf-8", status)

    def send_error_json(self, message: str, status: int = 400):
        self.send_json({"error": message}, status)

    def body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise core.WorkbenchError("Invalid Content-Length") from exc
        if length <= 0 or length > 20 * 1024 * 1024:
            raise core.WorkbenchError("Request body is empty or too large")
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise core.WorkbenchError(f"Invalid JSON request: {exc}") from exc
        if not isinstance(value, dict):
            raise core.WorkbenchError("Request body must be a JSON object")
        self.sent = value
        return value

    @staticmethod
    def query(parsed) -> dict:
        return parse_qs(parsed.query, keep_blank_values=True)

    @staticmethod
    def one(query: dict, name: str, default: str = "") -> str:
        return query.get(name, [default])[0]

    @staticmethod
    def flag(query: dict, name: str) -> bool:
        return Handler.one(query, name).lower() in ("1", "true", "yes", "on")

    @staticmethod
    def safe_file(root: Path, relative: str) -> Path:
        if "\x00" in relative:
            raise core.WorkbenchError("Invalid path")
        candidate = (root / relative).resolve()
        try:
            candidate.relative_to(root.resolve())
        except ValueError as exc:
            raise core.WorkbenchError("Path is outside the served folder", 404) from exc
        if not candidate.is_file():
            raise core.WorkbenchError("File not found", 404)
        return candidate

    def serve_file(self, path: Path, *, plain: bool = False, download: str | None = None):
        content_type = "text/plain; charset=utf-8" if plain else mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") and "charset" not in content_type:
            content_type += "; charset=utf-8"
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise core.WorkbenchError(f"Cannot read file: {exc}") from exc
        self.send_bytes(data, content_type, download=download)

    def record_filters(self, query: dict) -> dict:
        tier_text = self.one(query, "tier")
        try:
            tier = int(tier_text) if tier_text else None
        except ValueError as exc:
            raise core.WorkbenchError("Invalid record tier") from exc
        return {
            "source": self.one(query, "source") or None,
            "tier": tier,
            "driver": self.one(query, "driver", "all"),
            "all_versions": self.flag(query, "all_versions"),
            "include_archive": self.flag(query, "include_archive"),
        }

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = self.query(parsed)
        try:
            if path == "/api/health":
                page = (Path(__file__).parent / "static" / "app.js").stat().st_mtime
                return self.send_json({"ok": True, "fresh": program() == STARTED_WITH, "page": page})
            if path == "/api/log":
                return self.send_json(core.logged())
            if path == "/api/summary":
                return self.send_json({
                    "tanks": len(core.tank_ids()), "maps": len(core.map_ids()),
                    "record_files": len(core.record_files(core.records_paths(True))), "tools": len(TOOLS),
                })
            if path == "/api/all":
                return self.send_json(core.everything())
            if path.startswith("/api/history/"):
                return self.send_json(core.history(path.rsplit("/", 1)[-1]))
            if path.startswith("/thumb/"):
                return self.serve_file(self.safe_file(core.TANK_DIR / "thumbs", path[len("/thumb/"):]))
            if path.startswith("/font/"):
                return self.serve_file(self.safe_file(core.ROOT / "assets" / "fonts", path[len("/font/"):]))
            if path == "/api/roster":
                return self.send_json(core.roster())
            if path.startswith("/api/tank/"):
                return self.send_json(core.get_tank(path.rsplit("/", 1)[-1]))
            if path == "/api/tree":
                return self.send_json(core.tree())
            if path == "/api/maps":
                return self.send_json(core.maps())
            if path.startswith("/api/map/"):
                return self.send_json(core.get_map(path.rsplit("/", 1)[-1]))
            if path.startswith("/api/document/"):
                return self.send_json(core.get_document(path.rsplit("/", 1)[-1]))
            if path == "/api/records":
                return self.send_json(core.analyze_records(**self.record_filters(query)))
            if path == "/api/records.csv":
                return self.send_bytes(core.records_csv(**self.record_filters(query)).encode("utf-8-sig"), "text/csv; charset=utf-8", download="tanks-records.csv")
            if path == "/api/records.raw":
                return self.send_bytes(core.record_raw(self.one(query, "file")).encode("utf-8"), "text/plain; charset=utf-8")
            if path == "/api/tools":
                return self.send_json(TOOLS)
            if path == "/api/jobs":
                return self.send_json(self.server.jobs.list())
            if path.startswith("/api/jobs/"):
                return self.send_json(self.server.jobs.get(path.rsplit("/", 1)[-1]))
            if path == "/api/validate":
                return self.send_json(core.validate_project())
            if path == "/" or path == "/index.html":
                return self.serve_file(Path(__file__).parent / "static" / "index.html")
            if path.startswith("/static/"):
                return self.serve_file(self.safe_file(Path(__file__).parent / "static", path[len("/static/"):]))
            if path == "/site" or path.startswith("/site/"):
                relative = path[len("/site"):].lstrip("/") or "index.html"
                return self.serve_file(self.safe_file(core.WEBSITE_DIR, relative))
            if path.startswith("/docs/"):
                return self.serve_file(self.safe_file(core.ROOT / "docs", path[len("/docs/"):]), plain=True)
            if path == "/README.md":
                return self.serve_file(core.ROOT / "README.md", plain=True)
            raise core.WorkbenchError("Not found", 404)
        except core.WorkbenchError as exc:
            self.send_error_json(str(exc), exc.status)
        except Exception as exc:
            traceback.print_exc()
            self.send_error_json(f"Internal workbench error: {exc}", 500)

    def do_POST(self):
        self.sent = None
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            # Other websites open in the same browser have no say here.
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).netloc != self.headers.get("Host"):
                raise core.WorkbenchError("Not from this page", 403)
            if path == "/api/save":
                self.server.jobs.none_writing()
                return self.send_json(core.save_changes(self.body().get("changes")))
            if path == "/api/log":
                data = self.body()
                if data.get("about") not in ("tree", "tanks"):
                    raise core.WorkbenchError("Only changes of tanks and the tree are noted")
                core.log("not saved yet", data["about"], data.get("data"), data.get("words"))
                return self.send_json({"ok": True})
            if path == "/api/tree":
                self.server.jobs.none_writing()
                return self.send_json(core.save_tree(self.body().get("tree")))
            if path == "/api/gun":
                data = self.body()
                return self.send_json(core.other_gun(data.get("id"), data.get("guns"), data.get("kind")))
            if path == "/api/balance":
                data = self.body()
                return self.send_json(core.auto_balance(data.get("id"), data.get("changes") or {}, data.get("keep") or [], data.get("ignore") or []))
            if path == "/api/archive":
                self.server.jobs.none_fighting()
                return self.send_json(core.archive_records())
            if path == "/api/undo":
                self.server.jobs.none_writing()
                return self.send_json(core.undo_save())
            if path == "/api/open":
                name = self.body().get("name")
                if name not in core.DOCUMENTS or not hasattr(os, "startfile"):
                    raise core.WorkbenchError("This file cannot be opened from here", 404)
                os.startfile(core.DOCUMENTS[name])
                return self.send_json({"ok": True})
            if path.startswith("/api/tank/") and path.endswith("/scale"):
                self.server.jobs.none_writing()
                return self.send_json(core.scale_tank(path[len("/api/tank/"):-len("/scale")], self.body().get("factor")))
            if path.startswith("/api/map/"):
                id_ = path.rsplit("/", 1)[-1]
                data = self.body()
                return self.send_json({"map": core.save_map(id_, data.get("map", data))})
            if path.startswith("/api/document/"):
                name = path.rsplit("/", 1)[-1]
                data = self.body()
                return self.send_json({"document": core.save_document(name, data.get("data", data))})
            if path == "/api/jobs":
                data = self.body()
                return self.send_json(self.server.jobs.start(data.get("tool", ""), data.get("params") or {}), 201)
            if path.startswith("/api/jobs/") and path.endswith("/stop"):
                job_id = path[len("/api/jobs/"):-len("/stop")].strip("/")
                return self.send_json(self.server.jobs.stop(job_id))
            raise core.WorkbenchError("Not found", 404)
        except core.WorkbenchError as exc:
            self.send_error_json(str(exc), exc.status)
        except Exception as exc:
            traceback.print_exc()
            self.send_error_json(f"Internal workbench error: {exc}", 500)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Open the local Tanks data and simulation workbench")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: loopback only)")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port, or 0 for a free port")
    parser.add_argument("--open", action="store_true", help="open the workbench in the default browser")
    args = parser.parse_args(argv)
    server = WorkbenchServer((args.host, args.port), Handler)
    host = "127.0.0.1" if args.host in ("0.0.0.0", "::") else args.host
    url = f"http://{host}:{server.server_address[1]}/"
    print(f"Tanks Workbench: {url}", flush=True)
    print("Press Ctrl+C to stop. Tool jobs run from the project directory.", flush=True)
    if args.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.jobs.stop_all()
        server.server_close()


if __name__ == "__main__":
    main()
