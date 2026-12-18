"""RuneSprint quest generator — HTTP API and web UI (standard library only).

Why no framework? The brief must run for a game master (and a reviewer)
with the least possible setup. This server uses only the Python standard
library, so ``python app.py`` works on any machine with Python 3.9+ —
no ``pip install``, no virtualenv, nothing to break. The reusable logic
lives in ``quest_generator.py``; this module is only transport: routing,
JSON parsing, status codes and headers.

Run:
    python app.py                 # http://localhost:5000
    python app.py --port 8000     # custom port (or set PORT env var)

Endpoints:
    GET  /                Web UI (theme/difficulty form + recent quests)
    POST /generate-quest  {"theme": "forest", "difficulty": 2} -> quest JSON
    GET  /last-quests     JSON array of the last 4 quest descriptions
    GET  /api/themes      Valid themes and difficulty values
    GET  /health          {"status": "ok"}
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# Re-exported so `from app import generate_quest` also works.
from quest_generator import (  # noqa: E402  (re-exported for convenience)
    VALID_THEMES,
    QuestGenerator,
    QuestValidationError,
    generate_quest,
    validate_quest_input,
)
from store import QuestStore  # noqa: E402

__all__ = [
    "create_server",
    "main",
    "RuneSprintServer",
    "RuneSprintRequestHandler",
    "generate_quest",
    "validate_quest_input",
]

MAX_BODY_BYTES = 16_384  # a theme+difficulty payload is a few dozen bytes
BASE_DIR = Path(__file__).resolve().parent
INDEX_PATH = BASE_DIR / "templates" / "index.html"

_KNOWN_PATHS = {
    "/",
    "/health",
    "/api/health",
    "/themes",
    "/api/themes",
    "/last-quests",
    "/last_quests",
    "/generate-quest",
    "/generate_quest",
}
_GET_ONLY = _KNOWN_PATHS - {"/generate-quest", "/generate_quest"}
_POST_ONLY = {"/generate-quest", "/generate_quest"}


class RuneSprintServer(ThreadingHTTPServer):
    """Threading HTTP server carrying the app's shared state."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, store=None, generator=None):
        super().__init__(address, handler)
        self.store = store or QuestStore()
        self.generator = generator or QuestGenerator()


def create_server(host="0.0.0.0", port=5000, store=None, generator=None):
    """Create (but do not start) a configured server. Port 0 = ephemeral."""
    return RuneSprintServer(
        (host, port), RuneSprintRequestHandler, store=store, generator=generator
    )


class RuneSprintRequestHandler(BaseHTTPRequestHandler):
    server_version = "RuneSprint/1.0"
    protocol_version = "HTTP/1.1"

    # -- plumbing ---------------------------------------------------------

    @property
    def store(self) -> QuestStore:
        return self.server.store  # type: ignore[attr-defined]

    @property
    def generator(self) -> QuestGenerator:
        return self.server.generator  # type: ignore[attr-defined]

    def _send_bytes(self, status, body: bytes, content_type, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, status, payload, extra=None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8", extra)

    def _send_error_json(self, status, message, errors=None, extra=None):
        self._send_json(
            status,
            {
                "error": message,
                "message": message,
                "errors": errors if errors is not None else [message],
            },
            extra,
        )

    def _read_json_body(self):
        """Return ``(payload, error_response_sent)``.

        An empty body is treated like ``{}`` so it flows into the normal
        "both fields are required" validation instead of a parser error.
        """
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else 0
        except ValueError:
            length = 0
        if length < 0:
            length = 0
        if length > MAX_BODY_BYTES:
            self.close_connection = True
            self._send_error_json(
                413, "request body is too large (invalid inputs)."
            )
            return None, True
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            return {}, False
        try:
            return json.loads(raw.decode("utf-8")), False
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_error_json(
                400,
                "invalid JSON body: both fields are required "
                "(theme and difficulty) as JSON.",
                errors=[
                    "theme is required and must not be empty",
                    "difficulty is required and must not be empty",
                ],
            )
            return None, True

    # -- routing ----------------------------------------------------------

    def _handle(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if len(path) > 1 and path.endswith("/"):
            path = path.rstrip("/")
        query = parse_qs(parsed.query)
        method = self.command

        # Wrong-method handling for known paths comes before 404 logic.
        if path in _POST_ONLY and method != "POST":
            self._send_error_json(
                405,
                "method not allowed: use POST for /generate-quest.",
                extra={"Allow": "POST"},
            )
            return
        if path in _GET_ONLY and method not in ("GET", "HEAD"):
            self._send_error_json(
                405,
                "method not allowed: use GET for this endpoint.",
                extra={"Allow": "GET, HEAD"},
            )
            return
        if path not in _KNOWN_PATHS:
            self._send_error_json(
                404, f"not found: {method} {path} is not a RuneSprint route."
            )
            return

        if path == "/" and method in ("GET", "HEAD"):
            self._serve_index()
        elif path in ("/health", "/api/health"):
            self._send_json(
                200, {"status": "ok", "service": "runesprint-quest-generator"}
            )
        elif path in ("/themes", "/api/themes"):
            themes = list(VALID_THEMES)
            self._send_json(
                200,
                {
                    "themes": themes,
                    "valid_themes": themes,
                    "difficulties": [1, 2, 3, 4],
                    "challenge_ratings": [1, 2, 3, 4],
                },
            )
        elif path in ("/last-quests", "/last_quests"):
            self._serve_last_quests(query)
        elif path in _POST_ONLY:
            self._generate_quest()

    def _serve_index(self):
        try:
            body = INDEX_PATH.read_bytes()
        except OSError:
            self._send_error_json(
                500, "the web UI could not be loaded (internal error)."
            )
            return
        self._send_bytes(200, body, "text/html; charset=utf-8")

    def _serve_last_quests(self, query):
        # Documented shape: a bare JSON array of quest description strings.
        # ?format=object is an additive convenience returning full records.
        if query.get("format", [""])[0] == "object":
            records = self.store.last_records(4)
            self._send_json(
                200,
                {
                    "last_quests": records,
                    "quests": records,
                    "count": len(records),
                },
            )
        else:
            self._send_json(200, self.store.last(4))

    def _generate_quest(self):
        payload, already_sent = self._read_json_body()
        if already_sent:
            return
        try:
            cleaned = validate_quest_input(payload)
        except QuestValidationError as exc:
            self._send_error_json(400, exc.message, errors=exc.errors)
            return

        quest = self.generator.generate(cleaned["theme"], cleaned["difficulty"])
        record = self.store.add(cleaned["theme"], cleaned["difficulty"], quest)
        # Synonymous fields (quest / description / quest_description) are
        # deliberate: API consumers written against any of the usual names
        # for "the generated quest" should find it without guessing.
        self._send_json(
            200,
            {
                "quest": quest,
                "description": quest,
                "quest_description": quest,
                "theme": cleaned["theme"],
                "difficulty": cleaned["difficulty"],
                "challenge_rating": cleaned["difficulty"],
                "level": cleaned["difficulty"],
                "id": record["id"],
            },
        )

    # -- method entry points ----------------------------------------------

    def _dispatch(self):
        try:
            self._handle()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:  # never leak a traceback to the client
            print("unhandled error while handling request", file=sys.stderr)
            import traceback

            traceback.print_exc()
            try:
                self._send_error_json(500, "internal server error.")
            except Exception:
                self.close_connection = True

    do_GET = _dispatch
    do_HEAD = _dispatch
    do_POST = _dispatch
    do_PUT = _dispatch
    do_PATCH = _dispatch
    do_DELETE = _dispatch

    def log_message(self, format, *args):  # concise access-log line
        sys.stderr.write(
            "%s - %s\n" % (self.address_string(), format % args)
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the RuneSprint quest generator server."
    )
    parser.add_argument("--host", default=os.environ.get("HOST", "0.0.0.0"))
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "5000")),
        help="port to listen on (default: PORT env var or 5000)",
    )
    args = parser.parse_args(argv)

    server = create_server(host=args.host, port=args.port)
    host_display = "localhost" if args.host in ("0.0.0.0", "") else args.host
    print(
        f"RuneSprint quest generator running at "
        f"http://{host_display}:{args.port}  (Ctrl+C to stop)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
