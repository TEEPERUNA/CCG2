# Company Brain

Internal support app for **Ember Island IT Services** (fictional). The goal is to help support technicians look up a laptop, find its customer and current support agreement, review past tickets, and open the current support guide.

## Current status

- PostgreSQL contains the course sample data. FastAPI provides endpoints for customers, devices, tickets, support agreements, and guides.
- The packaged desktop app checks the live server and database via `/api/health`. The Devices screen uses one bundled demo laptop, `LT-1042`. [Live device lookup is tracked in issue #9](https://github.com/TEEPERUNA/CCG2/issues/9).

## Architecture

```mermaid
flowchart LR
    C["Desktop client<br/>Python + PySide6"]
    subgraph PX["Proxmox · 3 LXC containers"]
        N["LXC 1 · Nginx<br/>reverse proxy, TLS"]
        A["LXC 2 · FastAPI<br/>business logic"]
        D[("LXC 3 · PostgreSQL<br/>records, guides, PDFs")]
    end
    C -- "HTTPS / JSON" --> N
    N -- "HTTP (private network)" --> A
    A -- "SQL" --> D
```

- Nginx (LXC 1) is the application's entry point. The direct HTTPS address serves `/api/health`. Access to the deployed API's data endpoints goes through an SSH tunnel to Nginx.
- The API (LXC 2) and the database (LXC 3) communicate over the private container network.
- The client never connects to the database directly.

## Tech stack

| Layer | Technology |
| --- | --- |
| Desktop client | Python + PySide6 |
| API | Python + FastAPI, Pydantic |
| Database access | SQLAlchemy 2 + Alembic |
| Database | PostgreSQL (full-text search for guides) |
| Reverse proxy | Nginx with TLS certificates signed by the project lab CA |
| Quality | pytest + Ruff, GitHub Actions |
| Project management | GitHub Projects board |
| Deployment | Debian/Ubuntu LXC + systemd |

## Data model

```mermaid
erDiagram
    CUSTOMERS ||--o{ LAPTOPS : owns
    CUSTOMERS ||--o{ SUPPORT_TICKETS : has
    CUSTOMERS ||--o{ SUPPORT_AGREEMENTS : has
    LAPTOPS |o--o{ SUPPORT_TICKETS : "optional link"
    GUIDES ||--|{ GUIDE_VERSIONS : has
    LOAN_INVENTORY
```

Rules:
- Every laptop, agreement and ticket belongs to a customer. A ticket can also reference a laptop, and if it does, that laptop must belong to the same customer.
- **Agreement in force:** `valid_from <= date <= valid_until`, and the end date counts as part of the agreement.
- **Guide in force:** a `published` or `archived` version whose effective dates include the requested date. **Drafts never take effect.**
- The loan inventory is a snapshot, so the client must show it as "last recorded status", not as confirmed availability.

## Team split

Each person owns one layer and also builds one feature through all layers (database, API and UI), so everyone can explain the whole system.

| Person | Layer | Container | Feature slice |
| --- | --- | --- | --- |
| A (Juho) | Data and database: schema, Alembic migrations, importer, search indexes | LXC 3 | Tickets |
| B (Erik) | Backend API: endpoints, business rules, OpenAPI docs, tests | LXC 2 | Agreements and PDFs |
| C (Teemu) | Desktop client: views, API client, Markdown guide viewer | – | Guide search and version history |
| D (Stas) | Infra, DevOps and docs: Proxmox, network, Nginx, CI, board | LXC 1 | Loan inventory |

### Schedule

| Week | Work |
| --- | --- |
| 1 | Together: API contract (`backend/app/schemas.py`), data model, repo, board, issues |
| 2 | A: schema and importer · B: core endpoints and tests · C: views with mock data · D: containers, Nginx, CI |
| 3 | Everyone builds their slice. C connects the client to the real API. D does the first deploy. |
| 4 | Test the LT-1042 scenario end to end, fix bugs, finish docs. Everyone deploys once themselves. |
| Bonus | RAG (A + B), web frontend (C + D) |

### Working rules
- One issue per task on the board: owner, status and acceptance criteria.
- Short-lived branch per issue, then a PR, then a review **by someone from another layer**, then a green CI run, then merge to `main`.
- A 15-minute demo every week.

## Acceptance scenario

A customer calls at 17:30 on Friday 20 November 2026: laptop **LT-1042** will not start.

1. Search for LT-1042. The app shows the customer, West Quay Accounting (CUST-002).
2. Open the agreement in force, AGR-002-2026B (Premium). It includes one loan laptop.
3. Review earlier tickets for the laptop (HD-218).
4. Find and open the current after-hours guide (GUIDE-103) with its Markdown formatting.

## Repository

| Directory | Contents |
| --- | --- |
| [`backend/`](backend/README.md) | FastAPI app, database setup, API documentation, and systemd service unit |
| [`client/`](client/README.md) | PySide6 desktop client and API connection check |
| [`deployment/`](https://github.com/TEEPERUNA/CCG2/tree/main/deployment) | Lab deployment guide, Nginx configurations, and environment template |
| [`docs/`](docs/API_RESPONSE_EXAMPLES.md) | API response examples |
| `sample-data/` | Not in the repository. Download the course data from the course portal, see [Get the course data](backend/README.md#get-the-course-data) |

## Quick start

### Packaged lab demo

1. Open a successful [Desktop builds run](https://github.com/TEEPERUNA/CCG2/actions/workflows/desktop-build.yml) and download the Windows or Linux artifact. On Windows, extract the ZIP and open `Company-Brain-Windows.exe`. See the [packaged app instructions](https://github.com/TEEPERUNA/CCG2/blob/main/client/README.md#open-the-packaged-lab-app) for Linux.
2. The app checks `https://vamk.net:33004/api/health` with certificate verification enabled. **Backend and database are reachable** confirms the connection. This check works without an SSH tunnel.
3. Open **Devices**, enter `LT-1042`, and click **Search**. The demo record shows a Dell Latitude 5450 owned by West Quay Accounting.

See the [deployment guide](https://github.com/TEEPERUNA/CCG2/blob/main/deployment/README.md#windows-https-check-through-the-tunnel) to reach the deployed API's data endpoints over HTTPS through the tunnel.

### Local development

Use Python 3.12 to match CI. The backend and desktop client each have their own virtual environment and `pyproject.toml`.

1. Start FastAPI locally with SQLite. See the [backend setup](backend/README.md#run-locally) for Windows and Linux commands and backend checks.
2. In a second terminal, follow the [desktop client setup](client/README.md#run-the-mock-demo) to install and launch the client from source.
3. Click **Check server connection**. The window should show **Backend and database are reachable.**

The local connection check goes directly to FastAPI at `http://127.0.0.1:8000`.
