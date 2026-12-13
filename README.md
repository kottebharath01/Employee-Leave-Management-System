# Employee Leave & Approval Workflow Management System

Internal full-stack web application for submitting leave requests, tracking annual balances, enforcing leave & holiday rules, approving or rejecting team requests with an immutable audit trail, and viewing in-app notifications.

---

## Live Demo

- **Frontend (Vercel):** https://employee-leave-management-system-fj.vercel.app
- **Backend API (Render):** https://employee-leave-management-system-1-yse6.onrender.com/api/v1/
- **Database:** Neon PostgreSQL

The live demo has no seeded demo employees. Accounts are created by an admin in Django Admin (`/admin/`). The demo logins in [RUNNING.md](RUNNING.md) work only on a local setup. The free-tier backend sleeps when idle, so the first request after a pause can take up to a minute.

---

## Features by Role

- **All Active Employees (`Employee`, `Team Lead`, `Manager`, `Senior Manager`, `Director`, `CEO`, `HR Associate`, `HR Executive`, `HR Manager`, `HR Director`, `Admin`):**
  - Sign in with email and password (`sessionStorage` JWT auth with automatic access-token refresh).
  - View personal summary totals (`Total this year`, `Taken`, `Available to apply` after pending requests, `Pending requests`), balance cards per leave type, and recent requests on the Dashboard.
  - Preview working days (weekends and public holidays excluded), balance impact, and designated approver before submitting.
  - Apply for leave (`Paid`, `Sick`, `Casual`, `Unpaid`) and track statuses or cancel `Pending` / future `Approved` requests with history details on My Leaves.
  - View per-user unread count and recent notifications via the in-app notification bell (mark one read, mark all read, 60s visibility-aware polling).
- **Direct Managers (`can_approve` with active direct reports):**
  - View pending leave requests for direct reports on Dashboard (`Pending approvals` card) and `/approvals` (oldest first, paginated).
  - Approve (optional comment up to 500 characters) or reject (mandatory comment up to 500 characters) direct reports' `Pending` requests.
- **Out-of-Team Approvers (`HR Director`, `Admin`):**
  - Active `HR Director` and `Admin` users receive `can_approve: true` from `can_employee_approve` even with no direct reports, granting access to Dashboard's `Pending approvals` card, `/approvals`, and `/api/v1/approvals/pending/`. They can decide direct reports' `Pending` requests and any `Pending` request whose applicant has a missing (`None`) or inactive manager (e.g., `EMP001` CEO).
  - `Admin` (`is_staff=True`, plus created superusers) can administer records via Django Admin (`/admin/`, with `ApprovalHistory` strictly read-only).
- **HR Profile Flag (`HR Associate`, `HR Executive`, `HR Manager`, `HR Director`, `Admin`):**
  - `/api/v1/auth/login/` and `/api/v1/auth/me/` return `can_view_all_requests: true` for `HR_VIEW_ALL_ROLES` (`core/constants.py`), and `IsHRStaff` is defined in `core/permissions.py`. In Version 1, no API endpoint or UI screen uses `can_view_all_requests` or `IsHRStaff` to list all employees' requests (`leaves/requests/` is self-scoped and `/approvals/pending/` uses `IsApprover`).

---

## Stack

- **Backend:** Python `3.11.9`, Django `5.2.19`, Django REST Framework `3.18.3`, `djangorestframework_simplejwt 5.5.1`, `django-cors-headers 4.9.0`, `django-environ 0.14.0`, `psycopg2-binary 2.9.13`, `PyJWT 2.15.1`, `black 26.10.1`
- **Frontend:** JavaScript, React `19.3.1`, React Router `7.18.7`, Axios `1.21.1`, Tailwind CSS `4.3.5` (`@tailwindcss/vite 4.3.5`), Vite `8.4.0`, `oxlint 1.94.0`, Prettier `3.10.1`
- **Database:** Local PostgreSQL `18.7` (`employee_leave_db`, time zone `Asia/Kolkata`)

---

## Project Structure

```text
Employee-Leave-Management-System/
├── backend/
│   ├── accounts/          # Custom Employee model, JWT login/refresh/me, dev seed & reset commands
│   ├── approvals/         # Pending approvals queue, transactional approve/reject, ApprovalHistory
│   ├── config/            # Django settings, settings_test (MD5 test-only), urls, /health/, /api/v1/
│   ├── core/              # Role groups, permissions (IsActiveEmployee, IsApprover), designated approver
│   ├── departments/       # Department model
│   ├── holidays/          # Public Holiday calendar model
│   ├── leaves/            # LeaveType, LeaveBalance, LeaveRequest, rule engine & transactional services
│   ├── notifications/     # In-app Notification model, transactional hooks, notification API
│   ├── .env.example
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── public/            # favicon.svg
│   ├── src/
│   │   ├── api/           # axios.js (401 refresh), tokenStorage.js, leavesApi.js, notificationsApi.js
│   │   ├── components/    # AppLayout, NotificationBell, ApprovalDecisionModal, CancelLeaveModal, DetailModal, shared UI
│   │   ├── context/       # AuthContext & AuthProvider
│   │   ├── pages/         # LoginPage, DashboardPage, ApplyLeavePage, MyLeavesPage, ApprovalsPage, NotFoundPage
│   │   ├── utils/         # apiError.js, dateFormat.js (Asia/Kolkata)
│   │   ├── App.jsx
│   │   └── index.css      # Tailwind v4 @theme design tokens
│   ├── .env.example
│   ├── .oxlintrc.json
│   ├── .prettierrc
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── docs/
│   └── PROGRESS.md        # Detailed phase history, architectural decisions, and test logs
├── backups/               # Gitignored local pg_dump archives
├── .gitignore
├── README.md
└── RUNNING.md             # Full 18-step Windows PowerShell setup, runbook & troubleshooting
```

---

## Quick Start

Follow the step-by-step Windows PowerShell instructions in [RUNNING.md](RUNNING.md) to set up PostgreSQL, `.env` files, migrations, demo data, and both servers.

---

## API Overview

| Group | Method & Path | Purpose |
| --- | --- | --- |
| Health | `GET /health/` | Returns PostgreSQL connectivity check (`200` / `503`) |
| Root | `GET /api/v1/` | API status metadata (`200`) |
| Admin | `/admin/` | Django Admin interface (`ApprovalHistory` read-only) |
| Auth | `POST /api/v1/auth/login/` | Email/password login (`5/minute` IP throttle), returns `{access, refresh, user}` |
| Auth | `POST /api/v1/auth/refresh/` | Refreshes access token (rejects inactive/deleted users with `401`) |
| Auth | `GET /api/v1/auth/me/` | Authenticated profile (`id`, `role`, `department`, `manager`, permission flags) |
| Leaves | `GET /api/v1/leaves/types/` | Lists leave types (`Paid`, `Sick`, `Casual`, `Unpaid`) |
| Leaves | `GET /api/v1/leaves/balances/` | Current year's balances (`?year=YYYY`, pending-aware `available`) |
| Leaves | `POST /api/v1/leaves/requests/preview/` | Calculates working days, balance impact, approver, and validity without writing |
| Leaves | `GET /api/v1/leaves/requests/` | Paginated caller requests (`?status=`, `?page=`, `?page_size=`, max `50`) |
| Leaves | `POST /api/v1/leaves/requests/` | Creates a `Pending` request (`201`), notifies designated approver |
| Leaves | `GET /api/v1/leaves/requests/<id>/` | Request details + `approval_history` (owner-scoped, `404` otherwise) |
| Leaves | `POST /api/v1/leaves/requests/<id>/cancel/` | Cancels `Pending` or pre-start `Approved` request; restores `used_days` if approved |
| Approvals | `GET /api/v1/approvals/pending/` | Paginated oldest-first pending queue for eligible approvers (`403` for non-approvers) |
| Approvals | `POST /api/v1/approvals/<id>/approve/` | Approves under locks, re-checks rules (`allow_past_start=True`), increments `used_days` |
| Approvals | `POST /api/v1/approvals/<id>/reject/` | Rejects with required comment (`<= 500` chars), logs history and notifies applicant |
| Notifications | `GET /api/v1/notifications/` | Paginated caller notifications (`?is_read=true\|false`), newest first |
| Notifications | `GET /api/v1/notifications/unread-count/` | Returns `{"unread_count": n}` for the authenticated user |
| Notifications | `POST /api/v1/notifications/<id>/read/` | Idempotently marks an owned notification read |
| Notifications | `POST /api/v1/notifications/mark-all-read/` | Marks all unread notifications for the caller read |

---

## Roles & Approval Rules Summary

- **No self-approval (`400`):** Nobody may approve or reject their own request (`400 {"detail": "You cannot approve or reject your own leave request."}`), checked before eligibility in `approvals/services.py`.
- **Eligibility (`can_approver_decide_request` / `is_approver_for_applicant`):**
  - An inactive or unauthenticated caller fails `IsActiveEmployee` (`401`); a missing request or inactive `approver` returns `404` (`approve/` also blocks an inactive applicant during validation with `400`).
  - If the applicant has an active direct `manager`, **only** that direct manager is eligible to approve or reject; every other user (including `HR Director`, `Admin`, and other team managers) receives `404`.
  - Only when the applicant has no `manager` (`None`) or their `manager` is inactive (`is_active=False`) may an active `HR Director` or `Admin` decide; any other employee still receives `404`.
  - Calling `/api/v1/approvals/pending/` additionally requires `IsApprover` (`403` otherwise).
- **Leave calculation & balances:** Working days skip Saturdays, Sundays, and seeded holidays in `Asia/Kolkata`. Requests cannot span multiple calendar years, cannot overlap existing `Pending` or `Approved` requests, and require sufficient pending-aware balance (`total - used - other Pending days`) unless `requires_balance=False` (`Unpaid`).
- **Concurrency & audit:** Write flows lock rows strictly in order (`Employee` -> `LeaveRequest` -> `LeaveBalance`) inside `transaction.atomic()`, and `ApprovalHistory` rows are strictly append-only (`objects.create()` only).

---

## Before Deployment

- [x] **Done:** Replace dev/placeholder secrets with strong production secrets (`DJANGO_SECRET_KEY` configured in Render env; dev `SEED_DEV_PASSWORD` rotated locally and unused in production).
- [x] **Done:** Set `DJANGO_DEBUG=False` and configure `DJANGO_ALLOWED_HOSTS` via environment variables.
- [x] **Done:** Make CORS and CSRF origins env-driven (`DJANGO_CORS_ALLOWED_ORIGINS` and `DJANGO_CSRF_TRUSTED_ORIGINS` configured for Vercel and Render).
- [x] **Done:** Provision managed Neon PostgreSQL (`DATABASE_URL` with `sslmode=require`) and seed reference data.
- [ ] **Open:** Configure a shared cache backend for DRF `ScopedRateThrottle` so multi-worker `5/minute` login throttling enforces limits consistently across workers (currently mitigated by running Gunicorn with a single worker).

---

## Deployment

| Service | Configuration & Environment Variable Names |
| --- | --- |
| **Render** (Backend API) | Root directory: `backend`<br>Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate --noinput`<br>Start command: `gunicorn config.wsgi:application --workers 1 --threads 4 --bind 0.0.0.0:$PORT`<br>Health check path: `/api/v1/`<br>Env vars: `DATABASE_URL`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_CORS_ALLOWED_ORIGINS`, `PYTHON_VERSION`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` |
| **Vercel** (Frontend SPA) | Root directory: `frontend`, Vite preset<br>Env var: `VITE_API_URL` (baked in at build time; redeploy after changing) |
| **Neon** (PostgreSQL) | Direct (non-pooled) connection string with `sslmode=require` |

### Operations Notes

- Do not run `seed_dev_data` or `reset_dev_passwords` in production (both refuse to run when `DEBUG` is `False`).
- First-time production setup: run `migrate`, `seed_reference_data`, `createsuperuser`, and `ensure_leave_balances` from a local shell with `DATABASE_URL` temporarily set to the Neon connection string, then clear `DATABASE_URL` afterward.
- Each January, and after adding new employees in `/admin/`, run `ensure_leave_balances` (balances are tracked per year and are not created automatically).
- Login throttling uses per-process memory, so Gunicorn runs a single worker; configuring a shared cache is a Version 2 item.

---

## Known Limitations

- **My Leaves status filter only:** `My Leaves` filters by `?status=` (`My Leaves.png` shows a type filter that the Version 1 backend does not expose).
- **Notification click marks read only:** `NotificationSerializer` returns `id`, `leave_request`, `message`, `is_read`, and `created_at` with no route/type field, so clicking a notification marks it read without guessing navigation.
- **Per-IP login throttle:** Uses DRF default in-memory cache and throttles by IP (`5/minute`).
- **Circular designated-approver deadlock:** Simultaneous submits by mutually designated approvers (e.g., `EMP001` CEO and `EMP007` HR Director) can rarely trigger a PostgreSQL FK deadlock (`500`), mitigated in the UI by preserving form inputs and advising retry.
- **Client-side token storage:** JWT tokens live in browser `sessionStorage` for Version 1 (requires strict XSS hygiene).
- **Inferred tablet/mobile/bell layouts:** Only desktop screenshots existed for Login, Dashboard, Apply Leave, My Leaves, and Approvals; tablet, mobile, and notification bell layouts were inferred and reviewed manually.
- **Inactive-only team edge case:** A manager whose direct reports are all inactive receives `403` on `/approvals/pending/` while remaining eligible to reject by direct ID.

---

## Planned Follow-Up Chores & Version 2

### Planned Follow-Up Chores (After Phase 9)
- `chore-shared-modal-hook` — Extract shared focus-trap / scroll-lock modal hook for [CancelLeaveModal.jsx](frontend/src/components/CancelLeaveModal.jsx) and [ApprovalDecisionModal.jsx](frontend/src/components/ApprovalDecisionModal.jsx).

### Version 2 Backlog
- Leave type deactivation (`is_active` support on `LeaveType`).
- Half-day leave requests and file attachments.
- Dedicated notifications page and leave-type filter on `My Leaves`.
- Password reset flow and per-account lockout with shared cache.
- Neon PostgreSQL deployment migration.
