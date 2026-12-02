# Project Progress

## Completed Phases

- **Phase 0 (Complete):** Initial project setup (repository, local PostgreSQL `employee_leave_db`, Django `config` project with `/health/` and `/api/v1/`, Vite + React JS frontend scaffold).

## Key Architectural Decisions

- **Time Zone:** `TIME_ZONE = "Asia/Kolkata"` (with `USE_TZ = True`) is set directly in `backend/config/settings.py`.
- **Environment & Secrets:** Secrets and database URLs are loaded via `django-environ` from `backend/.env` (gitignored); only `.env.example` files are committed.
- **Settings Safety:** `DJANGO_DEBUG` defaults to `False`, `DJANGO_SECRET_KEY` has no fallback default, and `ALLOWED_HOSTS` defaults to `localhost` and `127.0.0.1`.
- **JWT Lifetimes:** Access token lifetime defaults to 30 minutes (`JWT_ACCESS_TOKEN_EXPIRE_MINUTES`) and refresh token lifetime is 1 day.
- **Database & User Model Deferral:** `AUTH_USER_MODEL` and initial migrations are deferred to Phase 1 so the custom `accounts.Employee` model exists before the first migration.
- **Frontend Tooling:** Vite React (JavaScript) with exact pinned dependencies (`^`/`~` stripped), Tailwind CSS v4, Vite default `oxlint` (`.oxlintrc.json`), and Prettier.
