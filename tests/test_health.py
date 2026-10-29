"""
Unit test suite for the lightweight HTTP Health-Check Server.
Validates GET /health, GET /, HEAD /health, 404 handling, 405 method rejection,
server lifecycle (start/stop), and ensures zero secrets are exposed over HTTP.
"""

import io
import json
import unittest
from app.health_server import (
    HealthCheckHandler,
    HealthServer,
    start_health_server,
    stop_health_server,
)


class MockSocketConnection:
    """Mock socket connection for testing BaseHTTPRequestHandler without opening network sockets."""

    def __init__(self, raw_request: bytes):
        self._raw_input = io.BytesIO(raw_request)
        self.output = io.BytesIO()

    def makefile(self, mode: str, *args, **kwargs):
        if "w" in mode:
            return self.output
        return self._raw_input

    def sendall(self, data: bytes) -> None:
        self.output.write(data)


def simulate_http_request(raw_request: bytes) -> tuple[int, dict, str]:
    """Helper to simulate an HTTP request through HealthCheckHandler."""
    conn = MockSocketConnection(raw_request)
    HealthCheckHandler(conn, ("127.0.0.1", 12345), None)
    raw_response = conn.output.getvalue().decode("utf-8", errors="replace")

    # Parse status line and body
    lines = raw_response.split("\r\n")
    status_line = lines[0] if lines else ""
    parts = status_line.split(" ")
    status_code = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 500

    # Extract body (after double CRLF)
    body = raw_response.split("\r\n\r\n", 1)[1] if "\r\n\r\n" in raw_response else ""
    return status_code, raw_response, body


class TestHealthServer(unittest.TestCase):
    """Test suite for HTTP health-check handler and server lifecycle."""

    def test_get_health_returns_200_ok(self):
        """GET /health must return HTTP 200 with standard non-sensitive JSON."""
        status_code, raw_resp, body = simulate_http_request(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(status_code, 200)
        self.assertIn("Content-Type: application/json", raw_resp)
        parsed = json.loads(body)
        self.assertEqual(parsed, {"status": "ok", "service": "PlayOrderBot"})

    def test_get_root_returns_200_ok(self):
        """GET / must also return HTTP 200 for root probes."""
        status_code, raw_resp, body = simulate_http_request(b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(status_code, 200)
        self.assertIn("Content-Type: application/json", raw_resp)
        parsed = json.loads(body)
        self.assertEqual(parsed, {"status": "ok", "service": "PlayOrderBot"})

    def test_head_health_returns_200_without_body(self):
        """HEAD /health must return HTTP 200 with headers but empty body."""
        status_code, raw_resp, body = simulate_http_request(b"HEAD /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(status_code, 200)
        self.assertIn("Content-Type: application/json", raw_resp)
        self.assertEqual(body, "")

    def test_unknown_path_returns_404(self):
        """GET /unknown must return HTTP 404 with error JSON."""
        status_code, raw_resp, body = simulate_http_request(b"GET /unknown_path HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(status_code, 404)
        parsed = json.loads(body)
        self.assertEqual(parsed, {"error": "not_found"})

    def test_post_returns_405_method_not_allowed(self):
        """POST /health must return HTTP 405 Method Not Allowed."""
        status_code, raw_resp, body = simulate_http_request(b"POST /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertEqual(status_code, 405)
        parsed = json.loads(body)
        self.assertEqual(parsed, {"error": "method_not_allowed"})

    def test_no_sensitive_secrets_in_response(self):
        """Verify that response never includes secrets, tokens, or system info."""
        _, raw_resp, body = simulate_http_request(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
        # Ensure no sensitive keys or paths exist
        sensitive_keywords = ["token", "secret", "password", "database", "sqlite", "admin", "paisa", "bdt"]
        for kw in sensitive_keywords:
            self.assertNotIn(kw, body.lower())
            self.assertNotIn(kw, raw_resp.lower().split("\r\n\r\n")[0])

    def test_health_server_bind_and_lifecycle(self):
        """Verify that HealthServer binds to 0.0.0.0 and shuts down cleanly."""
        # Port 0 asks the OS to allocate a free ephemeral port
        server = HealthServer(host="0.0.0.0", port=0)
        started = server.start()
        self.assertTrue(started)
        self.assertGreater(server.server_port, 0)
        # Clean shutdown
        server.stop()
        self.assertIsNone(server._server)

    def test_helper_functions_lifecycle(self):
        """Verify start_health_server and stop_health_server convenience functions."""
        srv = start_health_server(host="0.0.0.0", port=0)
        self.assertIsNotNone(srv)
        self.assertGreater(srv.server_port, 0)
        stop_health_server(srv)
        # Calling stop on None must be safe
        stop_health_server(None)


if __name__ == "__main__":
    unittest.main()

