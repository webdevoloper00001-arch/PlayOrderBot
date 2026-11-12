"""
Lightweight HTTP Health-Check Server for PlayOrderBot.
Binds to 0.0.0.0 and a designated port (e.g., Render $PORT or local fallback).
Provides non-sensitive GET /health responses to keep container orchestrators alive
alongside the long-polling Telegram bot process.
"""

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import json
import logging
import threading
from typing import Optional

logger = logging.getLogger("PlayOrderBot.HealthServer")

# Non-sensitive static payload
HEALTH_PAYLOAD = json.dumps({
    "status": "ok",
    "service": "PlayOrderBot"
}).encode("utf-8")

NOT_FOUND_PAYLOAD = json.dumps({
    "error": "not_found"
}).encode("utf-8")

METHOD_NOT_ALLOWED_PAYLOAD = json.dumps({
    "error": "method_not_allowed"
}).encode("utf-8")


class HealthCheckHandler(BaseHTTPRequestHandler):
    """Handles lightweight HTTP health check requests without exposing internal state or secrets."""

    server_version = "PlayOrderBot-Health/1.0"

    def do_GET(self) -> None:
        normalized_path = self.path.split("?")[0].rstrip("/")
        if normalized_path in ("/health", ""):
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(HEALTH_PAYLOAD)))
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()
            self.wfile.write(HEALTH_PAYLOAD)
        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(NOT_FOUND_PAYLOAD)))
            self.end_headers()
            self.wfile.write(NOT_FOUND_PAYLOAD)

    def do_HEAD(self) -> None:
        normalized_path = self.path.split("?")[0].rstrip("/")
        if normalized_path in ("/health", ""):
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(HEALTH_PAYLOAD)))
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()
        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(NOT_FOUND_PAYLOAD)))
            self.end_headers()

    def do_POST(self) -> None:
        self._send_method_not_allowed()

    def do_PUT(self) -> None:
        self._send_method_not_allowed()

    def do_DELETE(self) -> None:
        self._send_method_not_allowed()

    def _send_method_not_allowed(self) -> None:
        self.send_response(405)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(METHOD_NOT_ALLOWED_PAYLOAD)))
        self.end_headers()
        self.wfile.write(METHOD_NOT_ALLOWED_PAYLOAD)

    def log_message(self, format: str, *args) -> None:
        # Route access logs to standard logger at DEBUG level to avoid production log spam
        logger.debug("%s - - [%s] %s", self.address_string(), self.log_date_time_string(), format % args)


class HealthServer:
    """Manages the background HTTP health server lifecycle."""

    def __init__(self, host: str = "0.0.0.0", port: int = 8080) -> None:
        self.host = host
        self.port = port
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def server_port(self) -> int:
        if self._server:
            return self._server.server_port
        return self.port

    def start(self) -> bool:
        """Starts the HTTP health check server in a background daemon thread."""
        try:
            self._server = ThreadingHTTPServer((self.host, self.port), HealthCheckHandler)
            actual_port = self._server.server_port
            self._thread = threading.Thread(
                target=self._server.serve_forever,
                daemon=True,
                name="HealthCheckServerThread",
            )
            self._thread.start()
            logger.info("Health-check HTTP server listening on %s:%d (GET /health)", self.host, actual_port)
            return True
        except Exception as exc:
            logger.error("Failed to start Health-check HTTP server on %s:%d: %s", self.host, self.port, exc)
            return False

    def stop(self) -> None:
        """Gracefully shuts down and cleans up the HTTP health check server."""
        if self._server:
            logger.info("Stopping Health-check HTTP server...")
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception as exc:
                logger.warning("Error during health server shutdown: %s", exc)
            finally:
                self._server = None
                self._thread = None
                logger.info("Health-check HTTP server stopped.")


def start_health_server(host: str = "0.0.0.0", port: int = 8080) -> Optional[HealthServer]:
    """Factory function to instantiate and start a HealthServer safely."""
    server = HealthServer(host=host, port=port)
    success = server.start()
    return server if success else None


def stop_health_server(server: Optional[HealthServer]) -> None:
    """Helper to stop a HealthServer if active."""
    if server:
        server.stop()

