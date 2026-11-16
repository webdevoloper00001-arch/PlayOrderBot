"""
Tests for Phase 5: React + Vite + Tailwind Frontend Foundation.

Verifies:
1. web/dist build artifacts exist (index.html, JS, CSS bundles).
2. Telegram WebApp SDK inclusion and viewport configurations in index.html.
3. Server integration: app/webhook.py serves the real web/dist assets and SPA index.html.
4. Content Security Policy and cache-control headers on static frontend assets.
5. Path traversal protection on /admin/assets/*.
"""

import os
import unittest
from app.webhook import (
    ADMIN_CSP_HEADER,
    get_frontend_dist_dir,
    handle_webhook_request,
    reset_webhook_runtime,
)


class TestFrontendFoundation(unittest.TestCase):
    """Test suite verifying the Phase 5 frontend foundation and server integration."""

    def setUp(self):
        reset_webhook_runtime()
        self.dist_dir = get_frontend_dist_dir()
        self.assets_dir = os.path.join(self.dist_dir, "assets")

    def test_dist_index_html_exists_and_valid(self):
        """web/dist/index.html exists and contains necessary tags."""
        index_path = os.path.join(self.dist_dir, "index.html")
        self.assertTrue(os.path.isfile(index_path), f"Missing index.html at {index_path}")

        with open(index_path, "r", encoding="utf-8") as f:
            html = f.read()

        self.assertIn("telegram-web-app.js", html)
        self.assertIn('id="root"', html)
        self.assertIn("/admin/assets/", html)
        self.assertIn("viewport", html)

    def test_dist_assets_exist(self):
        """web/dist/assets contains compiled JS and CSS bundles."""
        self.assertTrue(os.path.isdir(self.assets_dir), f"Missing assets dir at {self.assets_dir}")
        files = os.listdir(self.assets_dir)

        js_files = [f for f in files if f.endswith(".js")]
        css_files = [f for f in files if f.endswith(".css")]

        self.assertGreater(len(js_files), 0, "No JS bundle found in dist/assets")
        self.assertGreater(len(css_files), 0, "No CSS bundle found in dist/assets")

    def test_server_serves_real_spa_fallback(self):
        """GET /admin and /admin/orders serve the real web/dist/index.html with CSP."""
        status, headers, body = handle_webhook_request(
            method="GET",
            path="/admin",
            headers={},
            body_bytes=b"",
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "text/html; charset=utf-8")
        self.assertEqual(headers["Content-Security-Policy"], ADMIN_CSP_HEADER)
        self.assertIn(b'<div id="root"></div>', body)
        self.assertIn(b"telegram-web-app.js", body)

        # Deep SPA route also resolves to index.html
        status2, headers2, body2 = handle_webhook_request(
            method="GET",
            path="/admin/orders",
            headers={},
            body_bytes=b"",
        )
        self.assertEqual(status2, 200)
        self.assertEqual(body2, body)

    def test_server_serves_real_static_assets(self):
        """GET /admin/assets/* serves actual compiled bundle files with proper headers."""
        files = os.listdir(self.assets_dir)
        js_file = next(f for f in files if f.endswith(".js"))

        status, headers, body = handle_webhook_request(
            method="GET",
            path=f"/admin/assets/{js_file}",
            headers={},
            body_bytes=b"",
        )
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers["Content-Type"])
        self.assertEqual(headers["Cache-Control"], "public, max-age=31536000, immutable")
        self.assertGreater(len(body), 100)

    def test_asset_traversal_protection(self):
        """Traversal attempts under /admin/assets/* are blocked with 403."""
        status, headers, body = handle_webhook_request(
            method="GET",
            path="/admin/assets/../../config.py",
            headers={},
            body_bytes=b"",
        )
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
