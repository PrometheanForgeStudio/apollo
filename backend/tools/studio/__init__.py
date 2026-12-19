"""`python -m tools studio`: start Apollo, and let agents work through it.

Agents started by the Studio get STUDIO_URL and STUDIO_THREAD_ID. With them, an agent's
pipeline runs become Studio jobs (queued, logged, their files shown), and it can show the
owner files or ask them a question at a checkpoint. The owner answers in the Studio and
the answer arrives as the agent's next message.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from tools.lib.paths import REPO_ROOT

DEFAULT_URL = "http://127.0.0.1:4851"
APOLLO_DIR = Path(os.environ.get("APOLLO_DIR", Path(__file__).resolve().parents[3]))


def base_url() -> str:
    return os.environ.get("STUDIO_URL", DEFAULT_URL).rstrip("/")


class StudioError(RuntimeError):
    pass


def call(path: str, body: dict | None = None, method: str | None = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base_url() + path, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        try:
            message = json.load(e).get("error", e.reason)
        except Exception:
            message = e.reason
        raise StudioError(f"Studio refused: {message}") from None
    except urllib.error.URLError as e:
        raise StudioError(f"Apollo is not running at {base_url()} ({e.reason}). "
                          "Start it with: python -m tools studio serve (runs apollo)") from None


def thread_id(required: bool = True) -> str | None:
    tid = os.environ.get("STUDIO_THREAD_ID")
    if required and not tid:
        raise StudioError("No STUDIO_THREAD_ID: show and ask work only for agents started from the Studio")
    return tid


def add_parser(subparsers: Any) -> None:
    parser = subparsers.add_parser("studio", help="Apollo: the web app, and the commands agents use to work through it")
    sub = parser.add_subparsers(dest="studio_cmd", required=True)

    serve = sub.add_parser("serve", help="Start the Studio web app (installs its packages the first time)")
    serve.add_argument("--port", type=int, default=4850)
    serve.add_argument("--production", action="store_true", help="Build once, then serve the built app (quicker pages)")
    serve.add_argument("--remote", action="store_true",
                       help="Listen on every network interface, for a phone over Tailscale. Needs STUDIO_TOKEN and STUDIO_HOSTS")

    run = sub.add_parser("run", help="Run a python -m tools command as a Studio job (queued with other heavy work)")
    run.add_argument("words", nargs="+", help="The command after `python -m tools`, e.g. asset prop \"a lantern\" --name lantern")
    run.add_argument("--wait", action="store_true", help="Wait for it, then print the end of its log and its files")
    run.add_argument("--wait-minutes", type=float, default=9,
                     help="With --wait: stop waiting (the job keeps running) after this long; then use `studio wait`")

    wait = sub.add_parser("wait", help="Wait for a Studio job, then print the end of its log and its files")
    wait.add_argument("id")
    wait.add_argument("--wait-minutes", type=float, default=9, help="Stop waiting (the job keeps running) after this long")

    sub.add_parser("jobs", help="List the latest Studio jobs")

    show = sub.add_parser("show", help="Show files to the owner in the agent's conversation")
    show.add_argument("paths", nargs="+", help="Repo-relative files: pictures, models, sounds, logs")
    show.add_argument("--note", default="", help="What to look at")

    ask = sub.add_parser("ask", help="Ask the owner at a checkpoint; their answer comes as your next message")
    ask.add_argument("question")
    ask.add_argument("--files", nargs="*", default=[], help="Files to show with the question")
    ask.add_argument("--options", default="", help="Comma-separated answers to offer, e.g. 'Approve,Change it'")


def _relative(paths: list[str]) -> list[str]:
    out = []
    repo_root = REPO_ROOT()
    for p in paths:
        full = Path(p) if os.path.isabs(p) else repo_root / p
        try:
            out.append(full.resolve().relative_to(repo_root).as_posix())
        except ValueError:
            raise StudioError(f"{p} is outside the repository") from None
        if not (repo_root / out[-1]).exists():
            raise StudioError(f"{p} does not exist")
    return out


def _print_job(job: dict, outputs: list[dict]) -> None:
    print(f"Job {job['id']}: {job['status']}" + (f" (exit {job.get('exitCode')})" if job.get("exitCode") is not None else ""))
    print(f"  {job['title']}")
    print(f"  {base_url()}/jobs/{job['id']}")
    if outputs:
        print("Files:")
        for f in outputs[:60]:
            print(f"  {f['path']}")


def _wait(job_id: str, minutes: float) -> int:
    deadline = time.time() + minutes * 60
    data = call(f"/api/jobs/{job_id}")
    while data["job"]["status"] in ("running", "queued") and time.time() < deadline:
        time.sleep(3)
        data = call(f"/api/jobs/{job_id}")
    job = data["job"]
    if job["status"] in ("running", "queued"):
        print(f"Still {job['status']} after {minutes:g} min (it keeps going). Check again with: "
              f"python -m tools studio wait {job_id}")
        return 0
    log = call(f"/api/jobs/{job_id}/tail").get("text", "")
    print("End of its log:\n" + "\n".join("  " + line for line in log.splitlines()[-40:]))
    _print_job(job, data.get("outputs", {}).get("files", []))
    return 0 if job["status"] == "completed" else 1


def _serve(args: Any) -> int:
    npm = shutil.which("npm")
    if not npm:
        print("npm is not installed: install Node.js first", file=sys.stderr)
        return 1
    if not APOLLO_DIR.is_dir():
        print(f"Apollo not found at {APOLLO_DIR}", file=sys.stderr)
        return 1
    if not (APOLLO_DIR / "node_modules").is_dir():
        subprocess.run([npm, "install"], cwd=APOLLO_DIR, check=True)
    host = "127.0.0.1"
    if args.remote:
        if not os.environ.get("STUDIO_TOKEN") or not os.environ.get("STUDIO_HOSTS"):
            print("--remote needs STUDIO_TOKEN (a long secret) and STUDIO_HOSTS (the names you open it by, "
                  "e.g. my-mac.tailnet-name.ts.net): see apollo/README.md", file=sys.stderr)
            return 1
        host = "0.0.0.0"
    env = {**os.environ, "STUDIO_PORT": str(args.port), "PORT": str(args.port)}
    if args.production:
        subprocess.run([npm, "run", "build"], cwd=APOLLO_DIR, check=True, env=env)
        command = [npm, "exec", "--", "next", "start", "-H", host, "-p", str(args.port)]
    else:
        command = [npm, "exec", "--", "next", "dev", "-H", host, "-p", str(args.port)]
    print(f"Apollo on http://{'127.0.0.1' if host == '127.0.0.1' else host}:{args.port}")
    return subprocess.call(command, cwd=APOLLO_DIR, env=env)


def handle_studio(args: Any) -> int:
    try:
        cmd = args.studio_cmd
        if cmd == "serve":
            return _serve(args)
        if cmd == "run":
            body = {"args": list(args.words)}
            if os.environ.get("STUDIO_THREAD_ID"):
                body["threadId"] = os.environ["STUDIO_THREAD_ID"]
            job = call("/api/jobs", body)
            where = "queued behind other heavy work" if job["status"] == "queued" else "started"
            print(f"Studio job {job['id']} {where}: {job['title']}\n  {base_url()}/jobs/{job['id']}")
            return _wait(job["id"], args.wait_minutes) if args.wait else 0
        if cmd == "wait":
            return _wait(args.id, args.wait_minutes)
        if cmd == "jobs":
            for job in call("/api/jobs?limit=20"):
                print(f"{job['id']}  {job['status']:<10} {job['title'][:100]}")
            return 0
        if cmd == "show":
            call(f"/api/threads/{thread_id()}/events", {"type": "show", "paths": _relative(args.paths), "text": args.note})
            print("Shown to the owner in the Studio.")
            return 0
        if cmd == "ask":
            options = [o.strip() for o in args.options.split(",") if o.strip()]
            event = call(f"/api/threads/{thread_id()}/events",
                         {"type": "ask", "text": args.question, "paths": _relative(args.files), "options": options})
            print(f"Asked the owner ({event['id']}). End your turn now: their answer arrives as your next message.")
            return 0
    except StudioError as e:
        print(str(e), file=sys.stderr)
        return 1
    return 1
