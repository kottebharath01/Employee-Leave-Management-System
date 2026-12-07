import runpy
import sys
from pathlib import Path
from unittest import skipUnless
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib.auth.hashers import make_password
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


class FastTestHasherTests(SimpleTestCase):
    """Verify fast MD5 test hasher activation and non-test command guard."""

    @skipUnless(
        settings.SETTINGS_MODULE == "config.settings_test",
        "Fast MD5 hasher is only active under config.settings_test.",
    )
    def test_md5_hasher_active_in_test_settings(self):
        self.assertEqual(
            settings.PASSWORD_HASHERS,
            ["django.contrib.auth.hashers.MD5PasswordHasher"],
        )
        hashed = make_password("throwaway-hash-check")
        self.assertTrue(hashed.startswith("md5$"))
        self.assertFalse(hashed.startswith("pbkdf2_"))

    def test_settings_test_guard_allows_only_safe_test_argv(self):
        settings_test_path = str(
            Path(settings.BASE_DIR) / "config" / "settings_test.py"
        )
        before_hashers = list(settings.PASSWORD_HASHERS)
        before_settings_module = settings.SETTINGS_MODULE

        allowed_cases = (
            ["manage.py", "test"],
            ["manage.py", "--verbosity", "2", "test"],
            ["manage.py", "test", "--verbosity", "2"],
        )
        for argv in allowed_cases:
            with self.subTest(argv=argv), patch.object(sys, "argv", argv):
                namespace = runpy.run_path(settings_test_path)
            self.assertEqual(settings.SETTINGS_MODULE, before_settings_module)
            self.assertEqual(
                namespace["PASSWORD_HASHERS"],
                ["django.contrib.auth.hashers.MD5PasswordHasher"],
            )

        blocked_cases = (
            ["manage.py", "runserver"],
            ["manage.py", "migrate"],
            ["manage.py", "migrate", "test"],
            ["manage.py", "seed_dev_data"],
            ["manage.py", "reset_dev_passwords"],
            ["manage.py", "shell"],
            ["manage.py", "createsuperuser"],
            ["manage.py", "changepassword"],
            ["manage.py", "makemigrations"],
            ["manage.py"],
        )
        for argv in blocked_cases:
            with self.subTest(argv=argv), patch.object(sys, "argv", argv):
                with self.assertRaises(RuntimeError):
                    runpy.run_path(settings_test_path)

        self.assertEqual(list(settings.PASSWORD_HASHERS), before_hashers)
