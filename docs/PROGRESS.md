# Project Progress

## Completed Phases

- **Phase 0 (Complete):** Initial project setup (repository, local PostgreSQL `employee_leave_db`, Django `config` project with `/health/` and `/api/v1/`, Vite + React JS frontend scaffold).
- **Phase 1 (Complete):** Database schema, custom `accounts.Employee` user model (`AbstractBaseUser` + `PermissionsMixin`, email login, 11 `EmployeeRole` choices), all 8 tables with constraints/indexes/delete rules, initial migrations, Django Admin registrations (`ApprovalHistory` strictly read-only, `Employee` delete disabled), idempotent `seed_dev_data` command, and 32 passing tests.

## Key Architectural Decisions

- **Time Zone:** `TIME_ZONE = "Asia/Kolkata"` (with `USE_TZ = True`) is set directly in `backend/config/settings.py`.
- **Environment & Secrets:** Secrets and database URLs are loaded via `django-environ` from `backend/.env` (gitignored); only `.env.example` files are committed. `SEED_DEV_PASSWORD` is read from `backend/.env` (defaulting to `""`), and `seed_dev_data` refuses to run when `DEBUG` is `False` or when `SEED_DEV_PASSWORD` is empty or matches the `.env.example` placeholder.
- **Settings Safety:** `DJANGO_DEBUG` defaults to `False`, `DJANGO_SECRET_KEY` has no fallback default, and `ALLOWED_HOSTS` defaults to `localhost` and `127.0.0.1`.
- **JWT Lifetimes:** Access token lifetime defaults to 30 minutes (`JWT_ACCESS_TOKEN_EXPIRE_MINUTES`) and refresh token lifetime is 1 day.
- **Database & User Model Deferral:** `AUTH_USER_MODEL = "accounts.Employee"` was configured before the first `makemigrations` and `migrate`.
- **Development Database & Manual Rebuild:** Local PostgreSQL is the development database; conversion to Neon is a separate task after the project is complete. `employee_leave_db` contained old-project tables; it was backed up and recreated manually before the first Django migrate. The dev database is rebuilt manually only.
- **ApprovalHistory Immutability:** `ApprovalHistory` immutability is enforced in the model (`save()`/`delete()`) and Django Admin (`has_add_permission`/`has_change_permission`/`has_delete_permission` returning `False`) only; Django QuerySet `update()`, `bulk_create()`, and `bulk_update()` bypass model `save()`/`delete()`, so services must never use them on `ApprovalHistory` (revisit with a database trigger if needed).
- **Frontend Tooling:** Vite React (JavaScript) with exact pinned dependencies (`^`/`~` stripped), Tailwind CSS v4, Vite default `oxlint` (`.oxlintrc.json`), and Prettier.
