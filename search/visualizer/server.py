#!/usr/bin/env python3
"""Local server for the visualizer page.

Serves visualizer.html and the research data read-only, saves the user's edits
to annotations.csv, and commits and pushes those edits in the background.

    uv run search/visualizer/server.py [--port 8000] [--no-git]

Then open http://localhost:8000.

Endpoints:
    GET  /                       visualizer.html (pulls fresh data first, at most once a minute)
    GET  /data/<name>.csv        sources, queries, leads, runlog, annotations, lock
    GET  /data/leads/<id>.md     saved full text for a lead, if any
    GET  /api/status             {"pull": ..., "sync": ..., "lock": ...}
    POST /api/annotation         {"lead_id": "L0001", "user_status"?: ..., "user_interest"?: ..., "user_notes"?: ...}
    POST /api/pull               pull now (ignores the once-a-minute limit)

Git rules (see README): only annotations.csv is ever staged or committed. If
researcher-owned files have uncommitted changes, a local researcher is
mid-run on this machine, so pulls and pushes wait until it has saved.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import csvdb  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
HTML = Path(__file__).resolve().parent / "visualizer.html"
DATA = csvdb.DATA_DIR
ANNOTATIONS = DATA.relative_to(REPO) / "annotations.csv"
RESEARCHER_PATHS = [str(DATA.relative_to(REPO) / f) for f in
                    ("sources.csv", "queries.csv", "leads.csv", "runlog.csv", "lock.csv", "leads")]
DATA_FILES = {m["file"] for m in csvdb.TABLES.values()}
LEAD_MD = re.compile(r"^/data/leads/(L\d{4,})\.md$")

PULL_EVERY = 60      # seconds between automatic pulls
BATCH_WINDOW = 30    # seconds of quiet before edits are committed
RETRY_EVERY = 60     # seconds between retries after a failed or deferred sync

io_lock = threading.Lock()   # serializes file writes and git commands
wake = threading.Event()
state = {
    "git": True,
    "pull": {"at": None, "ok": None, "message": "not pulled yet"},
    "sync": {"state": "idle", "pending": [], "last_edit": None, "last_push": None, "message": ""},
}


# --------------------------------------------------------------------------- git

def git(*args: str) -> tuple[bool, str]:
    try:
        proc = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def researcher_mid_run() -> bool:
    """True if researcher-owned files have uncommitted changes on this machine."""
    ok, out = git("status", "--porcelain", "--", *RESEARCHER_PATHS)
    return bool(out) if ok else False


def pull(force: bool = False) -> None:
    if not state["git"]:
        return
    last = state["pull"]["at"]
    if not force and last and time.time() - last < PULL_EVERY:
        return
    with io_lock:
        state["pull"]["at"] = time.time()
        if researcher_mid_run():
            state["pull"].update(ok=False, message="skipped: a local researcher has unsaved changes")
            return
        ok, out = git("pull", "--rebase", "--autostash")
        state["pull"].update(ok=ok, message="up to date" if ok else f"pull failed: {out[-500:]}")


def sync_once() -> None:
    """Commit pending annotation edits and push them."""
    sync = state["sync"]
    with io_lock:
        if researcher_mid_run():
            sync.update(state="waiting", message="waiting: a local researcher has unsaved changes")
            return
        sync["state"] = "pushing"
        _, changed = git("status", "--porcelain", "--", str(ANNOTATIONS))
        if changed:
            leads = sync["pending"] or ["edits"]
            msg = "annotations: " + ", ".join(leads[:10]) + (" ..." if len(leads) > 10 else "")
            ok, out = git("commit", "-m", msg, "--", str(ANNOTATIONS))
            if not ok:
                sync.update(state="failed", message=f"commit failed: {out[-500:]}")
                return
        sync["pending"] = []
        for _attempt in range(3):
            ok, out = git("pull", "--rebase", "--autostash")
            if not ok:
                sync.update(state="failed", message=f"pull failed: {out[-500:]}")
                return
            ok, out = git("push")
            if ok:
                sync.update(state="pushed", last_push=time.time(), message="all edits pushed")
                return
        sync.update(state="failed", message=f"push failed: {out[-500:]}")


def sync_worker() -> None:
    sync = state["sync"]
    while True:
        wake.wait(timeout=RETRY_EVERY)
        wake.clear()
        if sync["state"] not in ("pending", "waiting", "failed"):
            continue
        quiet = time.time() - (sync["last_edit"] or 0)
        if quiet < BATCH_WINDOW:
            time.sleep(BATCH_WINDOW - quiet)
            if time.time() - (sync["last_edit"] or 0) < BATCH_WINDOW:
                wake.set()  # more edits arrived; wait again
                continue
        sync_once()


# --------------------------------------------------------------------------- http

PLACEHOLDER = """<!doctype html><meta charset="utf-8"><title>search-agent</title>
<body style="font-family:system-ui;max-width:40em;margin:3em auto">
<h1>Visualizer not built yet</h1>
<p>The server is running. Ask the visualizer agent to build
<code>search/visualizer/visualizer.html</code>.</p>
<p>Data: {links}</p><p><a href="/api/status">/api/status</a></p>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "search-agent"

    def log_message(self, fmt, *args):  # quieter console
        if not self.path.startswith("/api/status"):
            sys.stderr.write("%s %s\n" % (self.command, self.path))

    def send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, code: int, obj) -> None:
        self.send(code, json.dumps(obj).encode(), "application/json")

    def local_host_ok(self) -> bool:
        # Refuse requests addressed to other host names (DNS-rebinding protection).
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host in ("localhost", "127.0.0.1"):
            return True
        self.send_json(403, {"error": "forbidden host"})
        return False

    def do_GET(self):
        if not self.local_host_ok():
            return
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            pull()
            if HTML.exists():
                self.send(200, HTML.read_bytes(), "text/html; charset=utf-8")
            else:
                links = ", ".join(f'<a href="/data/{f}">{f}</a>' for f in sorted(DATA_FILES))
                self.send(200, PLACEHOLDER.format(links=links).encode(), "text/html; charset=utf-8")
        elif path.startswith("/data/") and path[6:] in DATA_FILES:
            with io_lock:
                body = (DATA / path[6:]).read_bytes()
            self.send(200, body, "text/csv; charset=utf-8")
        elif m := LEAD_MD.match(path):
            md = DATA / "leads" / f"{m.group(1)}.md"
            if md.exists():
                self.send(200, md.read_bytes(), "text/markdown; charset=utf-8")
            else:
                self.send_json(404, {"error": "no saved text for this lead"})
        elif path == "/api/status":
            try:
                lock = csvdb.lock_holder()
            except csvdb.DataError as e:
                lock = {"error": str(e)}
            self.send_json(200, {"pull": state["pull"], "sync": state["sync"], "lock": lock, "git": state["git"]})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if not self.local_host_ok():
            return
        # Requiring JSON blocks cross-site form posts from other web pages.
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            self.send_json(415, {"error": "send application/json"})
            return
        if self.path == "/api/pull":
            pull(force=True)
            self.send_json(200, state["pull"])
            return
        if self.path != "/api/annotation":
            self.send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            lead_id = body.pop("lead_id")
            changes = {k: "" if v is None else str(v) for k, v in body.items()}
            with io_lock:
                row = csvdb.write_annotation(lead_id, changes)
        except (KeyError, ValueError, csvdb.DataError) as e:
            self.send_json(400, {"error": str(e)})
            return
        if state["git"]:
            sync = state["sync"]
            if lead_id not in sync["pending"]:
                sync["pending"].append(lead_id)
            sync.update(state="pending", last_edit=time.time(), message="saved locally; will push shortly")
            wake.set()
        self.send_json(200, row)


def main() -> None:
    p = argparse.ArgumentParser(description="Local server for the search-agent visualizer")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--no-git", action="store_true", help="never pull, commit, or push (edits stay local)")
    args = p.parse_args()
    state["git"] = not args.no_git
    if state["git"]:
        threading.Thread(target=sync_worker, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"visualizer: http://localhost:{args.port}  (git sync {'on' if state['git'] else 'off'}; Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if state["git"] and state["sync"]["state"] in ("pending", "waiting", "failed"):
            print("pushing pending edits before exit...")
            sync_once()
            print(state["sync"]["message"])


if __name__ == "__main__":
    main()
