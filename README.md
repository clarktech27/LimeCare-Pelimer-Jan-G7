# LimeCare – Digitizing Patient Records for Faster and Organized Healthcare

Django (templates) + PostgreSQL/Supabase clinic management system.

- **Live Deployment:** https://limecare.onrender.com *(Render free tier — first request after inactivity may take ~30–60s to wake up)*
- **GitHub Repository:** https://github.com/clarktech27/LimeCare-Pelimer-Jan-G7
- **Final SRS:** `docs/LimeCare-Pelimer-Jan-G7-SRS.pdf`

- **Project Development 1 (standard features):** registration, login/logout, role-based dashboards, profile view and edit.
- **Project Development 2 (core feature):** appointment scheduling, built as a full vertical slice (models and migrations, forms, views, URL routes and templates). It builds on patient registration (`/patients/`).
- **Project Development 3 (hardening):** custom 400/403/404/500 error pages, cancel confirmation page (`/appointments/<id>/cancel/`), transactional row-locked status updates, email-or-username login with 5-attempt lockout and 30-minute idle timeout, and 66 automated tests.
- **Project Development 4 (deployment & final SRS):** live HTTPS deployment on Render with Gunicorn, WhiteNoise static files, and Supabase PostgreSQL; Final SRS in `docs/LimeCare-Pelimer-Jan-G7-SRS.pdf`.

## Live Deployment & Test Accounts

- **Deployment Link:** https://limecare.onrender.com

| Role | Username | Email | Test Password |
|------|----------|-------|---------------|
| Admin | `clarkadmin` | `clarkadmin@yahoo.com` | `temblorjan12` |
| Registration Staff | `micohpadin` | `padin@gmail.com` | `LopezMicoh` |
| Doctor | `Ishigamisenku` | *(sign in with username)* | `drstoneSeas1` |
| Nurse | `wiljencanedo` | *(sign in with username)* | `princesWiljen32` |

> `/login/` accepts either username or email. Patients are managed clinic records (`/patients/`, `LC-YYYY-00001`), not login users.

## Core Feature: Appointment Scheduling (F-06)

Registration Staff and Admins book patients into a doctor's time slot. Doctors see their own schedule.

| Operation | How it works | URL |
|-----------|--------------|-----|
| Create | Book an appointment: patient, department, doctor, date and time, reason | `/appointments/new/` |
| Read | Appointment list with search by patient name or number, status filter, date filter and pagination; detail page | `/appointments/`, `/appointments/<id>/` |
| Update | Reschedule a Scheduled appointment; mark it Completed, Cancelled or No-show | `/appointments/<id>/reschedule/`, `/appointments/<id>/status/` |
| Delete | Cancel (soft delete). Records are never removed, so history stays accurate | `/appointments/<id>/status/` |

### Business rules enforced

| Rule | Description |
|------|-------------|
| BR-13 | Patients are deactivated, not deleted. Inactive patients cannot be booked. |
| BR-14 | The appointment must be scheduled for a future date and time. |
| BR-15 | The selected doctor must belong to the selected department. |
| BR-16 | A doctor cannot have two Scheduled appointments at the same date and time (form check plus a database constraint). |
| BR-17 | A patient can have at most one Scheduled appointment with the same doctor on the same day. |
| BR-18 | Status can only change from Scheduled to Completed, Cancelled or No-show, and never back to Scheduled. |

Every appointment stores the user who booked it (`created_by`, a ForeignKey to User). Appointments, patients, doctors and departments are linked by ForeignKeys that follow the SDD's ERD.

### Role access

| Role | Appointments |
|------|--------------|
| Admin | View all; book, reschedule and change the status of any appointment |
| Registration Staff | View all; book; reschedule or change the status of appointments they booked |
| Doctor | View only their own appointments (read-only) |
| Nurse | No access |

Appointment summaries (today, upcoming) appear on the Admin, Doctor and Registration dashboards. Logged-out users are redirected to `/login/`; roles without permission get a 403.

## Roles and Dashboards

| Role | Dashboard | URL |
|------|-----------|-----|
| Admin | User statistics, patient and appointment summary | `/dashboard/admin/` |
| Doctor, Nurse, Registration Staff | Staff home (Doctor and Registration also see appointment summaries) | `/dashboard/staff/` |

After login, each user is sent to the dashboard for their role. Other pages: `/register/`, `/login/`, `/logout/`, `/profile/`, `/profile/edit/`, `/patients/`, `/appointments/`, `/admin/` (Django admin).

## Local Setup
1. `python -m venv venv` then activate it (`venv\Scripts\activate` on Windows).
2. `pip install -r requirements.txt`
3. Create a Supabase project, then copy **Project Settings → Database → Connection string (URI)**.
4. `cp .env.example .env` (on Windows: `copy .env.example .env`) and fill in `DJANGO_SECRET_KEY` and `DATABASE_URL`. (`.env` is git-ignored.)
5. `python manage.py migrate`
6. `python manage.py createsuperuser`. Superusers get the **Admin** role; everyone who registers at `/register/` starts as **Registration Staff**.
7. `python manage.py runserver` → http://127.0.0.1:8000/

### Setting up users and data for appointments
Log in at `/admin/` with the superuser account, then:
1. **Departments:** add at least one department (e.g. Pediatrics).
2. **Users and Profiles:** register Doctor and Nurse accounts at `/register/` (or create them in `/admin/` → Users). Open **Profiles**, set each user's role, and assign a department (required for Doctors and Nurses).
3. **Doctor profiles:** for each Doctor, add a **Doctor profile** with specialization and a unique license number.
4. **Patients:** log in as Admin, Nurse or Registration Staff and register patients at `/patients/new/`.
5. **Book:** log in as Admin or Registration Staff and book at `/appointments/new/`.

## Deployment Steps (Render + Supabase)
1. **Production configuration (`deploy/production-settings` → `develop` → `main`):** Added `gunicorn>=23.0` to `requirements.txt` and updated `limecare/settings.py` so `DEBUG` defaults to `False`, `DJANGO_SECRET_KEY` and `DATABASE_URL` load from environment variables, `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` include the Render domain, `SECURE_PROXY_SSL_HEADER` and HTTPS cookie flags (`CSRF_COOKIE_SECURE`, `SESSION_COOKIE_SECURE`) are enabled on Render, and WhiteNoise (`CompressedStaticFilesStorage`) serves static files.
2. **Render Web Service setup:** Created a free **Python 3** Web Service on Render connected to `clarktech27/LimeCare-Pelimer-Jan-G7` deploying from the `main` branch.
3. **Build Command:**
   ```bash
   pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
   ```
4. **Start Command:**
   ```bash
   gunicorn limecare.wsgi:application
   ```
5. **Environment Variables set on Render (never committed to code):**
   - `PYTHON_VERSION=3.12.8`
   - `DEBUG=False`
   - `DJANGO_SECRET_KEY` *(generated production secret key)*
   - `DATABASE_URL` *(Supabase PostgreSQL IPv4 Session pooler URI on port `5432`)*
   - `ALLOWED_HOSTS=limecare.onrender.com`
   - `CSRF_TRUSTED_ORIGINS=https://limecare.onrender.com`
6. **Live verification:** Tested `https://limecare.onrender.com` in an incognito window to confirm public HTTPS access, CSS/static assets, login/logout for all 4 roles, Appointment Scheduling CRUD with sample data, and the custom 404 page (`/appointments/999999/`).

## Tests
Run the full automated test suite (66 tests across `accounts` and `clinic`):
```bash
python manage.py test
```

Run tests for a single app if needed:
- `python manage.py test clinic` (47 tests: patients, appointment scheduling, and hardening)
- `python manage.py test accounts` (19 tests: registration, login security, roles, and profiles)

It needs `DATABASE_URL` in `.env` pointing to a PostgreSQL server where the user can create a test database. On Supabase, `limecare.test_runner.SupabaseSafeRunner` automatically closes leftover pooler sessions on the test database before teardown.

## Branching
`main` (stable) ← `develop` (integration) ← work branches (`feature/<name>`, `fix/<issue>`, `hardening/<area>`, `test/<area>`, `deploy/<task>`). Work branches are merged into `develop` through pull requests; `develop` is merged into `main` when an increment is done.