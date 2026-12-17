import tempfile
from pathlib import Path

from django.test import Client, TestCase, override_settings


class HostingTests(TestCase):
    def test_health_endpoint_is_public(self):
        r = Client().get("/api/health/")
        self.assertEqual((r.status_code, r.json()), (200, {"status": "ok"}))

    def test_spa_fallback_only_when_dist_configured(self):
        self.assertEqual(Client().get("/transactions").status_code, 404)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "index.html").write_text("<html>app</html>")
            with override_settings(FRONTEND_DIST=d):
                r = Client().get("/transactions")
                self.assertEqual(r.status_code, 200)
                self.assertIn(b"app", b"".join(r.streaming_content))
                self.assertEqual(Client().get("/api/nope/").status_code, 404)  # API paths never fall through to the SPA
