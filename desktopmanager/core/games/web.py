"""Die Server hinter den Anschlüssen für Spiele: HTTP für Chroma und GameSense, einfache Verbindungen für den Rest"""

from __future__ import annotations

import json
import logging
import socket
import socketserver
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .source import HOST

log = logging.getLogger(__name__)

MAX_BODY = 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60
    server_version, sys_version = "DesktopManager", ""

    def _handle(self) -> None:
        length = self.headers.get("Content-Length", "0")
        if not length.isdigit() or int(length) > MAX_BODY:
            self.close_connection = True
            return self._reply(413, {})
        raw = self.rfile.read(int(length))
        # Webseiten im Browser sollen das Licht nicht steuern können, Spiele schicken kein „Origin“
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        if self.headers.get("Origin") or host not in ("localhost", HOST, ""):
            return self._reply(403, {})
        try:
            body = json.loads(raw) if raw else None
        except (ValueError, RecursionError):
            return self._reply(400, {"error": "Kein lesbares JSON"})
        try:
            status, answer = self.server.route(self.command, self.path.split("?")[0], body)
        except Exception:
            log.exception("Anfrage eines Spiels")
            status, answer = 500, {}
        self._reply(status, answer)

    do_GET = do_POST = do_PUT = do_DELETE = _handle

    def _reply(self, status: int, answer) -> None:
        data = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, form, *args) -> None:
        log.debug(form, *args)


class _Quiet:
    """Bricht ein Spiel die Verbindung ab, ist das kein Fehler."""

    daemon_threads = True
    allow_reuse_address = True
    block_on_close = False
    closed = False

    def run(self) -> None:
        """Wartet ohne Zeitgeber auf Verbindungen, damit der Rechner im Leerlauf nicht aufwacht"""
        while not self.closed:
            self._handle_request_noblock()

    def shut(self) -> None:
        self.closed = True
        try:
            self.socket.shutdown(socket.SHUT_RDWR)  # weckt ``run``
        except OSError:
            pass
        self.server_close()

    def handle_error(self, request, client_address) -> None:
        log.debug("Verbindung abgebrochen")


class Web(_Quiet, ThreadingHTTPServer):
    pass


class Plain(_Quiet, socketserver.ThreadingTCPServer):
    pass
