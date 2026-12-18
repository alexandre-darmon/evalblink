"""Helpers of ``test_e2e.py`` and ``test_live.py``: the real ``evalblink``
command in its own process, and a fake model server it talks to over HTTP."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Another interpreter to test: CI points it at the one the wheel is installed in.
PYTHON = os.environ.get("EVALBLINK_E2E_PYTHON")
VENDORS = ("openai", "anthropic")

# The command, with OpenRouter and the vendors at the fake server's address.
DRIVER = """
import os
from evalblink import main, openrouter, providers
base = os.environ["E2E_SERVER"]
openrouter.OPENROUTER_URL = base + "/openrouter/chat/completions"
openrouter.OPENROUTER_MODELS_URL = base + "/openrouter/models"
for name, vendor in providers.CLOUD.items():
    vendor["base_url"] = base + "/" + name
main.main()
"""


class Result:
    def __init__(self, done, folder):
        self.code, self.out, self.err = done.returncode, done.stdout, done.stderr
        self.folder = folder

    def __repr__(self):  # what a failed assert shows
        return f"exit {self.code}\n--- stdout\n{self.out}\n--- stderr\n{self.err}"


def command(argv, server=None) -> list[str]:
    python = PYTHON or sys.executable
    how = ["-c", DRIVER] if server else ["-m", "evalblink"]
    return [python, *how, *map(str, argv)]


def environment(server=None, **extra) -> dict:
    """Nothing of the machine's keys, proxies or settings but ``PATH``."""
    keep = ("PATH", "HOME", "SYSTEMROOT", "TMPDIR", "TEMP", "VIRTUAL_ENV")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(PYTHONUTF8="1", COLUMNS="200", NO_PROXY="*")
    if not PYTHON:
        env["PYTHONPATH"] = str(ROOT)
    if server:
        env["E2E_SERVER"] = server.url
    return {**env, **extra}


def evalblink(folder, *argv, server=None, timeout=120, **env) -> Result:
    done = subprocess.run(
        command(argv, server),
        cwd=folder,
        env=environment(server, **env),
        capture_output=True,
        text=True,
        encoding="utf-8",
        stdin=subprocess.DEVNULL,
        timeout=timeout,
        check=False,
    )
    return Result(done, folder)


def records(folder) -> list[dict]:
    """The run records in ``folder/results``, oldest first."""
    paths = [p for p in Path(folder, "results").glob("*.json")]
    paths.sort(key=lambda p: p.stat().st_mtime_ns)
    return [json.loads(p.read_text(encoding="utf-8")) for p in paths]


def everything_written(folder) -> str:
    """Every file the command left, as one text (to look for secrets)."""
    files = [p for p in Path(folder).rglob("*") if p.is_file()]
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in files)


class FakeServer:
    """An OpenAI-compatible server. ``answer(request)`` returns a body, or
    ``(status, body)``; ``requests`` keeps what arrived: ``method``, ``path``,
    ``provider`` (the first part of the path), ``headers``, ``body``."""

    def __init__(self, answer):
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _serve(self):
                size = int(self.headers.get("Content-Length") or 0)
                request = {
                    "method": self.command,
                    "path": self.path,
                    "provider": self.path.split("/")[1],
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": json.loads(self.rfile.read(size)) if size else None,
                }
                outer.requests.append(request)
                answer = outer.answer(request)
                status, body = answer if isinstance(answer, tuple) else (200, answer)
                if request["provider"] != "openrouter" and "usage" in body:
                    body["usage"].pop("cost", None)  # only OpenRouter reports it
                data = json.dumps(body).encode()
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:  # the client left (the Ctrl-C test)
                    pass

            do_GET = do_POST = _serve

        self.answer = answer
        self._http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._http.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._http.server_port}"
        threading.Thread(target=self._http.serve_forever, daemon=True).start()

    def calls(self, provider=None) -> list[dict]:
        """The completion requests, of one provider or all."""
        return [
            r
            for r in self.requests
            if r["method"] == "POST" and provider in (None, r["provider"])
        ]

    def close(self):
        self._http.shutdown()
        self._http.server_close()


def reply(content, **usage) -> dict:
    usage = {"prompt_tokens": 100, "completion_tokens": 10, "cost": 0.0, **usage}
    return {
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": usage,
    }
