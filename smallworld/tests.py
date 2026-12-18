from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse


class HealthTests(TestCase):
    def test_health_reports_database_ready(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {"status": "ok", "database": "ok"},
        )

    def test_health_reports_database_failure(self):
        with patch("smallworld.views.connection.cursor", side_effect=DatabaseError("down")):
            response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(
            response.content,
            {"status": "error", "database": "unavailable"},
        )

    def test_health_reports_render_commit_when_available(self):
        with patch.dict("os.environ", {"RENDER_GIT_COMMIT": "abc123"}):
            response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(
            response.content,
            {"status": "ok", "database": "ok", "commit": "abc123"},
        )
