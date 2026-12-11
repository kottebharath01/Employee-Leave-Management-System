"""Test-only Django settings using MD5PasswordHasher for fast test runs."""

import sys

from config.settings import *  # noqa: F401, F403

_BLOCKED_COMMANDS = frozenset(
    {
        "runserver",
        "migrate",
        "seed_dev_data",
        "reset_dev_passwords",
        "shell",
        "createsuperuser",
        "changepassword",
        "makemigrations",
    }
)
# Blocks known risky commands (not a full allowlist) while allowing flags before "test".
_args = sys.argv[1:]
if "test" not in _args or any(cmd in _args for cmd in _BLOCKED_COMMANDS):
    raise RuntimeError(
        "config.settings_test can only be used when running 'manage.py test'."
    )

# MD5 is fast and cryptographically weak, so it is for tests only and never for real use.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]
