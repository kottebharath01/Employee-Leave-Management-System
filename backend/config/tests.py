from unittest.mock import MagicMock, patch

from django.db import DatabaseError
from django.test import SimpleTestCase


class HealthEndpointTests(SimpleTestCase):
    def test_health_returns_200_when_database_is_reachable(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1,)
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_cursor

        with patch("config.views.connection") as mock_connection:
            mock_connection.cursor.return_value = mock_cm
            response = self.client.get("/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "database": "postgresql"},
        )
        mock_cursor.execute.assert_called_once_with("SELECT 1;")

    def test_health_returns_503_when_database_fails(self):
        with patch("config.views.connection") as mock_connection:
            mock_connection.cursor.side_effect = DatabaseError("connection refused")
            response = self.client.get("/health/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {"status": "error", "database": "unavailable"},
        )

    def test_api_v1_status_returns_200(self):
        response = self.client.get("/api/v1/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "status": "ok",
                "service": "Employee Leave & Approval Workflow API",
                "version": "v1",
            },
        )
