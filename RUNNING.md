# Running Guide (Windows PowerShell)

Step-by-step instructions to set up, run, test, back up, and troubleshoot the Employee Leave & Approval Workflow Management System on Windows using PowerShell. Each code block contains one command.

---

## 1. Prerequisites

Ensure the following tools are installed:

- **Python `3.11.9`**
- **Node.js `v26.13.1` / npm `11.20.0`** *(version used during development)*
- **PostgreSQL `18.7`** (with `psql`, `pg_dump`, and `pg_restore` on `PATH`)

Verify installed versions:

```powershell
python --version
```

```powershell
node --version
```

```powershell
npm --version
```

```powershell
psql --version
```

---

## 2. Get the Code and Folder Layout

Clone the repository from GitHub (or copy the project folder to your machine), then enter the project root:

```powershell
git clone https://github.com/kottebharath01/Employee-Leave-Management-System.git
```

```powershell
Set-Location D:\Employee-Leave-Management-System
```

Key directories in the project root:

```text
Employee-Leave-Management-System\
├── backend\       # Django project (manage.py, requirements.txt, apps)
├── frontend\      # Vite + React SPA (package.json, src\)
├── docs\          # PROGRESS.md
├── backups\       # Local pg_dump backups (gitignored)
├── README.md
└── RUNNING.md
```

---

## 3. Create the Database `employee_leave_db`

Create the local PostgreSQL database once (enter the `postgres` user password when prompted):

```powershell
psql -U postgres -c "CREATE DATABASE employee_leave_db;"
```

---

## 4. Backend Virtual Environment and Install

Move into `backend\`:

```powershell
Set-Location backend
```

Create the virtual environment:

```powershell
python -m venv venv
```

Install pinned dependencies from `backend\requirements.txt`:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 5. Backend `.env` Setup

From `backend\`, copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Open `backend\.env` and fill in your local values for these keys (never commit `backend\.env`):

- `DATABASE_URL` — PostgreSQL connection string (`postgres://postgres:YOUR_URL_ENCODED_PASSWORD@localhost:5432/employee_leave_db`)
- `DJANGO_SECRET_KEY` — Long random string for Django signing
- `DJANGO_DEBUG` — `True` for local development (`False` in production)
- `DJANGO_ALLOWED_HOSTS` — `localhost,127.0.0.1`
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` — Access token lifetime in minutes (default `30`)
- `SEED_DEV_PASSWORD` — Development password you choose for the 11 seeded demo accounts (must differ from the `.env.example` placeholder)

---

## 6. Run Migrations

From `backend\`, apply all Django migrations to `employee_leave_db`:

```powershell
.\venv\Scripts\python.exe manage.py migrate
```

---

## 7. Seed Demo Data

From `backend\`, seed departments, leave types, 11 employees, current-year balances, and holidays (`seed_dev_data` is idempotent and refuses to run if `DJANGO_DEBUG=False` or `SEED_DEV_PASSWORD` is missing/placeholder):

```powershell
.\venv\Scripts\python.exe manage.py seed_dev_data
```

If you later change `SEED_DEV_PASSWORD` in `backend\.env` and want to reset passwords for those 11 seeded accounts (keeping superuser `2726` untouched), run:

```powershell
.\venv\Scripts\python.exe manage.py reset_dev_passwords
```

---

## 8. Create a Superuser

From `backend\`, create a Django Admin superuser (prompts for email, first name, last name, employee code, and password):

```powershell
.\venv\Scripts\python.exe manage.py createsuperuser
```

---

## 9. Run the Backend

From `backend\`, start the Django development server on `http://localhost:8000`:

```powershell
.\venv\Scripts\python.exe manage.py runserver
```

---

## 10. Frontend Install and `.env`

In a new terminal from the project root, move into `frontend\`:

```powershell
Set-Location frontend
```

Install frontend packages cleanly from `package-lock.json`:

```powershell
npm install
```

Copy `.env.example` to `.env` (sets `VITE_API_URL=http://localhost:8000/api/v1`):

```powershell
Copy-Item .env.example .env
```

---

## 11. Run the Frontend

From `frontend\`, start the Vite dev server on `http://localhost:5173`:

```powershell
npm run dev
```

---

## 12. Demo Logins

These accounts exist only in a local database created with `seed_dev_data`. They are not available on the live demo.

All 11 seeded accounts from `backend\accounts\management\commands\seed_dev_data.py` share **the SEED_DEV_PASSWORD value** configured in your `backend\.env`:

| Code | Email | Name | Role | Department | Manager | Password |
| --- | --- | --- | --- | --- | --- | --- |
| `EMP001` | `ceo@example.com` | Aarav Mehta | `CEO` | Operations | `None` | the SEED_DEV_PASSWORD value |
| `EMP002` | `director.eng@example.com` | Priya Nair | `Director` | Engineering | `EMP001` | the SEED_DEV_PASSWORD value |
| `EMP003` | `sr.manager.eng@example.com` | Rohan Kapoor | `Senior Manager` | Engineering | `EMP002` | the SEED_DEV_PASSWORD value |
| `EMP004` | `manager.fin@example.com` | Neha Verma | `Manager` | Finance | `EMP001` | the SEED_DEV_PASSWORD value |
| `EMP005` | `lead.eng@example.com` | Vikram Rao | `Team Lead` | Engineering | `EMP003` | the SEED_DEV_PASSWORD value |
| `EMP006` | `employee.eng@example.com` | Ananya Iyer | `Employee` | Engineering | `EMP005` | the SEED_DEV_PASSWORD value |
| `EMP007` | `hr.director@example.com` | Kavita Desai | `HR Director` | HR | `EMP001` | the SEED_DEV_PASSWORD value |
| `EMP008` | `hr.manager@example.com` | Siddharth Joshi | `HR Manager` | HR | `EMP007` | the SEED_DEV_PASSWORD value |
| `EMP009` | `hr.exec@example.com` | Meera Patel | `HR Executive` | HR | `EMP008` | the SEED_DEV_PASSWORD value |
| `EMP010` | `hr.assoc@example.com` | Karan Sharma | `HR Associate` | HR | `EMP009` | the SEED_DEV_PASSWORD value |
| `EMP011` | `admin@example.com` | System Admin | `Admin` | Operations | `EMP001` | the SEED_DEV_PASSWORD value |

---

## 13. Run the Backend Tests

From `backend\`, always run tests using `config.settings_test` (uses test-only `MD5PasswordHasher` against PostgreSQL test database `test_employee_leave_db`; guarded against non-test commands). Expected result: **153 tests at the time of Phase 9**:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings_test -v 2
```

---

## 14. Run Lint, Prettier Check and Build

From `frontend\`, run lint:

```powershell
npm run lint
```

From `frontend\`, check code formatting:

```powershell
npx prettier --check src
```

From `frontend\`, run production build:

```powershell
npm run build
```

From `backend\`, check Python formatting with Black:

```powershell
.\venv\Scripts\black.exe --check config departments accounts leaves approvals notifications holidays core
```

---

## 15. Walk-Through of the Main Flows

1. **Apply & Cancel (`EMP006` — `employee.eng@example.com`):**
   - Sign in, inspect summary cards and balances on Dashboard (`/`).
   - Open `Apply Leave` (`/apply`), pick a future weekday range (`Paid` or `Unpaid`), verify live Summary (`Working days`, `Balance now`, `Balance after`, `Approver`), enter a reason, and click `Submit request`.
   - Confirm redirect to `My Leaves` (`/leaves`) with banner, inspect `Details`, and test cancelling a `Pending` or future `Approved` request.
2. **Approve & Reject (`EMP005` — `lead.eng@example.com`, or `EMP011` — `admin@example.com` for `EMP001`):**
   - Sign in as `EMP005`, open `Approvals` (`/approvals`), approve one request (optional comment) and reject another (required non-empty comment up to 500 characters).
   - Confirm approved requests deduct `used_days` and removed requests update the queue.
3. **In-App Notifications (`EMP005` & `EMP006`):**
   - Check the header/sidebar bell badge updates on login, panel open, and 60-second visible polling.
   - Click a notification to mark it read (note: clicking does not navigate), use `Mark all as read` to reset badge to hidden `0`, and sign in as `EMP006` to confirm approval/rejection notification delivery.

---

## 16. Backup the Database (`pg_dump -Fc`)

Run these commands from the **project root**. Ensure `backups\` exists first (create it if missing):

```powershell
New-Item -ItemType Directory -Force -Path backups
```

Create a compressed custom-format dump of `employee_leave_db`:

```powershell
pg_dump -U postgres -Fc -d employee_leave_db -f backups\employee_leave_db.dump
```

Verify the backup contents cleanly (read-only TOC listing):

```powershell
pg_restore -l backups\employee_leave_db.dump
```

> **Security notice:** Dump files contain employee records and password hashes. They must remain inside the gitignored `backups\` directory and must **never** be committed or shared.

---

## 17. Restore the Database (`pg_restore`)

Run these commands from the **project root**. Both `psql` and `pg_restore` prompt for the `postgres` user password. Restore safely into a **new empty database** first:

```powershell
psql -U postgres -c "CREATE DATABASE employee_leave_db_restore;"
```

```powershell
pg_restore -U postgres -d employee_leave_db_restore backups\employee_leave_db.dump
```

The Django app continues using `employee_leave_db` unless you change `DATABASE_URL` in `backend\.env`.

> **Warning:** Restoring directly over an active `employee_leave_db` with `pg_restore --clean` drops and destroys existing tables and data in `employee_leave_db`. Do not restore over `employee_leave_db` unless you intend to overwrite all current data.

---

## 18. Troubleshooting

- **Port `8000` or `5173` already in use:** Inspect the owning process ID and stop only the conflicting dev server before restarting:
  ```powershell
  Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue
  ```
- **Database connection failure (`OperationalError`):** Confirm PostgreSQL service is running, `employee_leave_db` exists, and any special characters in the `DATABASE_URL` password inside `backend\.env` are URL-encoded.
- **CORS blocked in browser:** Verify the frontend is opened at `http://localhost:5173` or `http://127.0.0.1:5173` (matching `CORS_ALLOWED_ORIGINS` in `backend\config\settings.py`) and `frontend\.env` points to `http://localhost:8000/api/v1`.
- **`429 Too Many Requests` on login:** Login is throttled at `5/minute` per IP address (`ScopedRateThrottle`). Wait 60 seconds before retrying.
- **Token expired / `401 Unauthorized`:** Access tokens default to 30 minutes (`JWT_ACCESS_TOKEN_EXPIRE_MINUTES`) and refresh tokens last 1 day; deactivated employees also receive `401`. Sign in again on `/login`.
- **Stale production build in `frontend\dist`:** Re-run `npm run build` in `frontend\` to regenerate updated assets.

---

## Before Deployment

- Replace `SEED_DEV_PASSWORD` and `DJANGO_SECRET_KEY` in `backend\.env` with strong production secrets, and rebuild or reset any seeded account passwords.
- Set `DJANGO_DEBUG=False` and configure `DJANGO_ALLOWED_HOSTS` in `backend\.env`.
- Update `CORS_ALLOWED_ORIGINS` in `backend\config\settings.py` to your production frontend origin(s).
- Configure a shared cache backend for DRF `ScopedRateThrottle` so multi-worker `5/minute` login throttling enforces limits consistently across workers.
- Plan PostgreSQL migration to Neon (or your managed production Postgres instance) as a separate deployment task.
