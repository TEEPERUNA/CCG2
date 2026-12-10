# Company Brain – Backend API (LXC 2)

FastAPI + SQLAlchemy 2 + PostgreSQL. Interactive docs at `/docs`, schema at `/openapi.json`.

## Run locally

Use Python 3.12. Run these commands from the repository root. The local API uses a SQLite database file by default.

### Windows PowerShell

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

### Linux or macOS

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m uvicorn app.main:app --reload
```

Open [the health endpoint](http://127.0.0.1:8000/api/health) and expect `{"status":"ok","database":"ok"}`. The [API documentation](http://127.0.0.1:8000/docs) is available while the server is running.

Run `python -m pytest -q`, `python -m ruff check .`, and `python -m ruff format --check .` from `backend/` to repeat the backend CI checks. The tests and CI use the small team-made dataset in `tests/fixtures/`, not the course data.

### Get the course data

The course dataset is not in this repository. Download the sample-data pack from the course portal and extract it as `sample-data/` in the repository root, next to `backend/`. It must contain `data/`, `agreements/` and `guides/`. Git ignores this folder, so never force-add it.

To load it into a fresh local database, run `python -m scripts.seed_dev ../sample-data` from `backend/` using the virtual environment's Python. For PostgreSQL, see the steps below.

### One-time reset for existing local SQLite data

If you seeded the local SQLite database before ticket timestamps were stored as UTC, old tickets
can display the wrong time. From `backend/`, run the command below once using the virtual
environment's Python. Leave `DATABASE_URL` unset to use the default local file
(`backend/company_brain_dev.db`).

```bash
python -m scripts.seed_dev ../sample-data --reset
```

This drops and recreates the tables and reloads the course sample data. Use it only for disposable
local SQLite data.

### Local PostgreSQL development

Alembic uses the SQLAlchemy models in `app/models.py` and the same `DATABASE_URL` as the API. Run these commands from `backend/` after installing the dependencies in `.venv`. For the course lab, see the [deployment instructions](../deployment/README.md).

1. Start a fresh local PostgreSQL database.

   ```text
   docker run -d --name cb-pg -e POSTGRES_USER=cb_api -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=company_brain -p 127.0.0.1:5432:5432 postgres:16
   docker exec cb-pg pg_isready -h 127.0.0.1 -U cb_api -d company_brain
   ```

   Repeat the readiness check until it reports `accepting connections`.

2. Set the database URL, apply the migration, and import the sample data. Stop any running local API before restarting it with the PostgreSQL URL.

   **Windows PowerShell**

   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg://cb_api:dev@127.0.0.1:5432/company_brain"
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\python.exe -m scripts.seed_dev ../sample-data --data-only
   ```

   **Linux or macOS**

   ```bash
   export DATABASE_URL="postgresql+psycopg://cb_api:dev@127.0.0.1:5432/company_brain"
   .venv/bin/alembic upgrade head
   .venv/bin/python -m scripts.seed_dev ../sample-data --data-only
   ```

   Import once into the fresh database. A second run fails on duplicate keys and rolls back.

3. Verify that the query returns `CUST-002 | 1 | 1 | 1`.

   ```text
   docker exec cb-pg psql -U cb_api -d company_brain -c "SELECT
     (SELECT customer_id FROM laptops WHERE device_id='LT-1042') AS lt1042_owner,
     (SELECT count(*) FROM support_tickets WHERE ticket_id='HD-218') AS hd218,
     (SELECT count(*) FROM support_agreements WHERE agreement_id='AGR-002-2026B') AS agr,
     (SELECT count(*) FROM guide_versions WHERE guide_id='GUIDE-103') AS guide103;"
   ```

4. Start the API using the command for your platform above, from the shell where you set `DATABASE_URL`.

**Changing the models.** Edit `app/models.py`, then use your virtual environment's Alembic to run
`alembic revision --autogenerate -m "<what changed>"`. Review the generated file in
`alembic/versions/`, run `alembic upgrade head`, and confirm that `alembic check` reports no
new operations. Ruff formats and lints new revisions through the hooks in `alembic.ini`.

## Layout

| Path | Contents |
| --- | --- |
| `app/models.py` | SQLAlchemy tables |
| `app/schemas.py` | Pydantic response models = the API contract. Share these with the client. |
| `app/services.py` | Business rules: agreement in force, guide version on a date, search |
| `app/routers/` | One file per resource |
| `alembic/` | Schema migrations; `versions/` holds one file per revision |
| `scripts/seed_dev.py` | Sample-data import with validation; `--data-only` after `alembic upgrade head` |
| `tests/` | API tests covering the README demo scenarios |

## Business rules

- **Dates.** Every date-sensitive endpoint takes `?on=YYYY-MM-DD`. The default is today in Europe/Helsinki.
- **Agreement in force.** `valid_from <= on <= valid_until`, and both ends count. CUST-002 had Business until 2026-09-30 and Premium from 2026-10-01.
- **Guide version on a date.** The guide must be `published` or `archived`, and `on` must fall within `effective_from` and `effective_until` (an empty end date means it never ends). **Drafts never take effect.**
- **Guide links.** The importer rewrites `[text](after-hours-support.md)` to `[text](guide:GUIDE-103)`. The client opens `guide:` links inside the app.
- **Agreement PDF sections.** The importer extracts *Staffed support hours*, *Loan laptop coverage* and *After-hours handling*, so the client can show them without opening the PDF.
- **Search.** PostgreSQL uses full-text search, with title matches ranked first. SQLite uses `ILIKE`.

## Endpoints

All responses are JSON unless noted otherwise. Errors return `{"detail": "..."}`, with **404** for an unknown ID and **422** for bad input, such as `on=friday`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | `{"status":"ok","database":"ok"}`, or 503 |
| GET | `/api/customers?query=` | Search by name or ID (partial, case-insensitive) |
| GET | `/api/customers/{id}?on=` | Full record: laptops, agreements, `agreement_in_force`, tickets |
| GET | `/api/customers/{id}/laptops` | Laptops |
| GET | `/api/customers/{id}/tickets` | Tickets, newest first |
| GET | `/api/customers/{id}/agreements?on=` | All agreements, each with `in_force` |
| GET | `/api/customers/{id}/agreements/in-force?on=` | The agreement in force, or 404 |
| GET | `/api/laptops?query=` | Search by device ID or serial number |
| GET | `/api/laptops/{id}` | Laptop and its `customer` |
| GET | `/api/laptops/{id}/tickets` | Tickets for the laptop, newest first |
| GET | `/api/tickets/{id}` | Ticket, `customer`, and `laptop` (null when not linked) |
| GET | `/api/agreements/{id}?on=` | Agreement metadata and PDF sections |
| GET | `/api/agreements/{id}/pdf` | `application/pdf`, inline |
| GET | `/api/guides?query=&on=` | Search the versions in force, with a snippet |
| GET | `/api/guides/{id}?on=` | Version in force with `content_md` and `other_versions` |
| GET | `/api/guides/{id}/versions` | All versions, including archived and draft |
| GET | `/api/guides/{id}/versions/{version}` | One specific version, any status |

### Examples

`GET /api/laptops/LT-1042`
```json
{
  "device_id": "LT-1042", "customer_id": "CUST-002", "manufacturer": "Dell",
  "model": "Latitude 5450", "serial_number": "EI-SAMPLE-1042",
  "operating_system": "Windows 11 Pro", "site": "Central Office", "status": "in_repair",
  "customer": {"customer_id": "CUST-002", "organisation_name": "West Quay Accounting",
               "support_email": "it@westquay.example", "site": "Central Office"}
}
```

`GET /api/customers/CUST-002/agreements/in-force?on=2026-11-20`
```json
{
  "agreement_id": "AGR-002-2026B", "customer_id": "CUST-002", "title": "Premium IT support",
  "support_plan": "Premium", "valid_from": "2026-10-01", "valid_until": "2027-09-30",
  "in_force": true, "pdf_url": "/api/agreements/AGR-002-2026B/pdf",
  "staffed_hours": "Monday to Friday, 08:00-16:00. The Service Desk handles requests during those hours.",
  "loan_laptop_coverage": "One loan laptop is included for an eligible failed company laptop. The technician must confirm inventory and arrange pickup before giving the customer a pickup time.",
  "after_hours_handling": "The duty technician handles urgent laptop failures reported outside staffed hours. A blocked employee with no usable work device qualifies for escalation."
}
```

`GET /api/guides?query=after hours&on=2026-11-20`
```json
[
  {"guide_id": "GUIDE-103", "version": "1.0", "title": "After-hours support",
   "status": "published", "effective_from": "2026-10-01", "effective_until": null,
   "updated": null, "snippet": "After-hours support Check the agreement The Service Desk is staffed…"}
]
```

`GET /api/guides/GUIDE-101?on=2026-11-12` returns version `1.0` (archived, Office A). Without `on`, it returns `2.0` (published, Office B).

`GET /api/tickets/HD-210` returns `"device_id": null, "laptop": null` together with the customer.

## Deploy on LXC 2

See `deploy/company-brain-api.service`. Nginx (LXC 1) proxies `/api/` to `http://<lxc2>:8000`. PostgreSQL (LXC 3) should accept connections from LXC 2 only.

### Database encoding must be UTF-8

The sample data contains non-ASCII text, such as `08:00–16:00` in GUIDE-101. In a container where `LANG=C`, PostgreSQL creates new databases as `SQL_ASCII`. The API and Alembic force a UTF-8 connection, so they still work, but create the database with UTF-8 so that every tool, including `psql`, reads the text correctly:

```sql
CREATE DATABASE company_brain WITH ENCODING 'UTF8' LC_COLLATE 'C.UTF-8' LC_CTYPE 'C.UTF-8'
  TEMPLATE template0 OWNER cb_migrate;
```

Check an existing database with `SHOW server_encoding;`. It should return `UTF8`. `SQL_ASCII` means the database was created without UTF-8.

### Verify a deployment

From `backend/` on any machine that can reach Nginx:

```bash
python -m scripts.verify_deploy https://10.0.3.104 --insecure     # self-signed certificate
```

It runs the acceptance checks of issues #8 and #14 and prints a Markdown checklist per issue to paste into the issue. CI runs the same checks against PostgreSQL in the `backend-postgres` job.
