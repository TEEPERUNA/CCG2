# Company Brain API examples

Use these responses as mock data for the PySide6 screens. They come from the FastAPI app seeded with the course sample data, and `backend/tests/test_api.py` checks the same behaviour. The examples use 20 November 2026 so the agreement and guide selection stays consistent with the Friday-evening demo. In normal use, omit the date to use today in Europe/Helsinki.

## Contract rules

### Base URL and paths
The client stores one base URL, such as `http://127.0.0.1:8000` locally or the Nginx HTTPS address when deployed. Every path below, including `pdf_url`, is relative to that base URL.

### Dates and times
- Date-sensitive endpoints take `?on=YYYY-MM-DD`. Without it, the API uses today in Europe/Helsinki.
- Only the customer record (`GET /api/customers/{id}`) and guide detail (`GET /api/guides/{id}`) return the date they used, in `as_of`. Agreement lists, the in-force agreement and guide search accept `on` but do not echo it, so the client keeps the date it sent.
- Dates (`valid_from`, `effective_from` and so on) use the form `YYYY-MM-DD`.
- `opened_at` always includes the Helsinki offset, for example `2026-11-20T17:30:00+02:00`, on both SQLite and PostgreSQL and whatever offset the imported value had. Parse it with `datetime.fromisoformat()` and display it as it is.

### Fields that can be null

| Response | Field | When it is null | What the UI shows |
| --- | --- | --- | --- |
| Ticket | `device_id` | Account or sign-in issues, such as HD-210 | "No laptop linked" |
| Ticket details | `laptop` | Same as `device_id` | Hide the laptop section |
| Ticket details | `resolution` | Ticket is still open (HD-230) | "Not resolved yet" |
| Customer record | `agreement_in_force` | No agreement covers the date | "No agreement in force on <as_of>" |
| Agreement | `staffed_hours`, `loan_laptop_coverage`, `after_hours_handling` | Section missing from the PDF | "See the PDF" |
| Guide | `effective_until` | The version has no end date. Drafts also have none, so null alone does not mean "in force". | "No end date". Decide "in force" from `status` (`published` or `archived`, never `draft`) and the effective dates. |
| Guide | `effective_from`, `updated` | `effective_from` is null for drafts; `updated` is often null | Leave empty |

All other fields are always present and never null. Lists are always arrays, possibly empty (`[]`), and never null.

### Empty list versus 404

| Situation | Status | Body | What the UI does |
| --- | --- | --- | --- |
| A search finds nothing (`/api/laptops?query=`, `/api/customers?query=`, `/api/guides?query=`) | 200 | `[]` | "No results" message. Not an error. |
| An ID that does not exist (`/api/laptops/{id}`, `/api/customers/{id}`, `/api/tickets/{id}`, `/api/agreements/{id}`, `/api/guides/{id}`, and their sub-lists such as `/api/laptops/{id}/tickets`) | 404 | `{"detail": "<text>"}` | Show `detail` to the user. |
| A record that exists but has no rows (a laptop with no tickets) | 200 | `[]` | Empty table |
| `/api/customers/{id}/agreements/in-force` when no agreement covers the date | 404 | `{"detail": "No agreement in force for CUST-003 on 2026-02-01"}` | "No agreement in force" |

IDs are not case-sensitive: `lt-1042` finds `LT-1042`.

### Errors

| Status | Body | Cause | What the UI does |
| --- | --- | --- | --- |
| 404 | `{"detail": "<text>"}` (string) | Unknown ID | Show `detail` |
| 422 | `{"detail": [ {...}, ... ]}` (list) | Invalid input, such as `on=friday` | Show "Invalid input" and log the list |
| 503 | `{"status": "degraded", "database": "down"}` | Only `/api/health`: the API runs but cannot reach PostgreSQL | "Server is up, database is down" |
| No response | – | Network, DNS, TLS or a stopped server (`httpx.RequestError`) | "Cannot reach the server" |

Note that `detail` is a string for 404 but a list for 422.

### Opening an agreement PDF
1. Take `pdf_url` from the agreement, for example `/api/agreements/AGR-002-2026B/pdf`.
2. Join it to the base URL: `httpx.URL(base_url).join(pdf_url)`, or `base_url.rstrip("/") + pdf_url`.
3. Download it with `httpx.get(...)`. The response is `200` with `Content-Type: application/pdf`.
4. Save the bytes to a temporary file named after `Content-Disposition` (`agr-002-2026b.pdf`) and open it with `QDesktopServices.openUrl(QUrl.fromLocalFile(path))`.

Do not open `pdf_url` directly in the browser without the base URL, because it is a relative path.

### Laptop lookup

**GET /api/laptops/LT-1042**

The laptop screen uses the nested customer to open the owning organisation. It loads ticket history separately.

```json
{
  "device_id": "LT-1042",
  "customer_id": "CUST-002",
  "manufacturer": "Dell",
  "model": "Latitude 5450",
  "serial_number": "EI-SAMPLE-1042",
  "operating_system": "Windows 11 Pro",
  "site": "Central Office",
  "status": "in_repair",
  "customer": {
    "customer_id": "CUST-002",
    "organisation_name": "West Quay Accounting",
    "support_email": "it@westquay.example",
    "site": "Central Office"
  }
}
```

### Customer search

**GET /api/customers?query=West%20Quay**

The same search field also accepts a customer ID, such as CUST-002.

```json
[
  {
    "customer_id": "CUST-002",
    "organisation_name": "West Quay Accounting",
    "support_email": "it@westquay.example",
    "site": "Central Office"
  }
]
```

### Customer record

**GET /api/customers/CUST-002?on=2026-11-20**

Use these arrays to populate the customer screen. The API sets each agreement's status for the requested date.

```json
{
  "customer_id": "CUST-002",
  "organisation_name": "West Quay Accounting",
  "support_email": "it@westquay.example",
  "site": "Central Office",
  "as_of": "2026-11-20",
  "laptops": [
    {"device_id": "LT-1041", "customer_id": "CUST-002", "manufacturer": "Dell", "model": "Latitude 5450", "serial_number": "EI-SAMPLE-1041", "operating_system": "Windows 11 Pro", "site": "Central Office", "status": "active"},
    {"device_id": "LT-1042", "customer_id": "CUST-002", "manufacturer": "Dell", "model": "Latitude 5450", "serial_number": "EI-SAMPLE-1042", "operating_system": "Windows 11 Pro", "site": "Central Office", "status": "in_repair"},
    {"device_id": "LT-1043", "customer_id": "CUST-002", "manufacturer": "Lenovo", "model": "ThinkPad L14", "serial_number": "EI-SAMPLE-1043", "operating_system": "Windows 11 Pro", "site": "Central Office", "status": "active"},
    {"device_id": "LT-1044", "customer_id": "CUST-002", "manufacturer": "HP", "model": "EliteBook 840", "serial_number": "EI-SAMPLE-1044", "operating_system": "Windows 11 Pro", "site": "Central Office", "status": "active"}
  ],
  "agreements": [
    {"agreement_id": "AGR-002-2026B", "customer_id": "CUST-002", "title": "Premium IT support", "support_plan": "Premium", "valid_from": "2026-10-01", "valid_until": "2027-09-30", "in_force": true, "pdf_url": "/api/agreements/AGR-002-2026B/pdf"},
    {"agreement_id": "AGR-002-2026A", "customer_id": "CUST-002", "title": "Business IT support", "support_plan": "Business", "valid_from": "2026-01-01", "valid_until": "2026-09-30", "in_force": false, "pdf_url": "/api/agreements/AGR-002-2026A/pdf"}
  ],
  "agreement_in_force": {
    "agreement_id": "AGR-002-2026B",
    "customer_id": "CUST-002",
    "title": "Premium IT support",
    "support_plan": "Premium",
    "valid_from": "2026-10-01",
    "valid_until": "2027-09-30",
    "in_force": true,
    "pdf_url": "/api/agreements/AGR-002-2026B/pdf",
    "staffed_hours": "Monday to Friday, 08:00-16:00. The Service Desk handles requests during those hours.",
    "loan_laptop_coverage": "One loan laptop is included for an eligible failed company laptop. The technician must confirm inventory and arrange pickup before giving the customer a pickup time.",
    "after_hours_handling": "The duty technician handles urgent laptop failures reported outside staffed hours. A blocked employee with no usable work device qualifies for escalation."
  },
  "tickets": [
    {"ticket_id": "HD-230", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-20T17:30:00+02:00", "title": "Laptop fails on Friday evening", "status": "open"},
    {"ticket_id": "HD-218", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-13T14:05:00+02:00", "title": "Laptop will not start", "status": "resolved"},
    {"ticket_id": "HD-214", "customer_id": "CUST-002", "device_id": "LT-1043", "opened_at": "2026-11-09T13:20:00+02:00", "title": "USB-C dock disconnects", "status": "resolved"}
  ]
}
```

### Laptop tickets

**GET /api/laptops/LT-1042/tickets**

```json
[
  {"ticket_id": "HD-230", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-20T17:30:00+02:00", "title": "Laptop fails on Friday evening", "status": "open"},
  {"ticket_id": "HD-218", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-13T14:05:00+02:00", "title": "Laptop will not start", "status": "resolved"}
]
```

### Ticket details

**GET /api/tickets/HD-218**

Select a ticket to load its description and resolution. A ticket such as HD-210 has null values for device_id and laptop. An unresolved ticket may have a null resolution.

```json
{
  "ticket_id": "HD-218",
  "customer_id": "CUST-002",
  "device_id": "LT-1042",
  "opened_at": "2026-11-13T14:05:00+02:00",
  "title": "Laptop will not start",
  "status": "resolved",
  "description": "No startup screen and no charging light when docked.",
  "resolution": "Tested with an approved charger directly. The laptop charged and started. A replacement dock cable resolved the original issue.",
  "customer": {
    "customer_id": "CUST-002",
    "organisation_name": "West Quay Accounting",
    "support_email": "it@westquay.example",
    "site": "Central Office"
  },
  "laptop": {
    "device_id": "LT-1042",
    "customer_id": "CUST-002",
    "manufacturer": "Dell",
    "model": "Latitude 5450",
    "serial_number": "EI-SAMPLE-1042",
    "operating_system": "Windows 11 Pro",
    "site": "Central Office",
    "status": "in_repair"
  }
}
```

### Agreement and PDF

**GET /api/customers/CUST-002/agreements/in-force?on=2026-11-20** returns the same JSON object as agreement_in_force in the customer record above. The customer record uses null when there is no agreement in force.

**GET /api/agreements/AGR-002-2026B/pdf** returns HTTP 200 with raw PDF bytes. For a mock, serve [the supplied Premium agreement](../sample-data/agreements/agr-002-2026b.pdf) directly.

```http
Content-Type: application/pdf
Content-Disposition: inline; filename="agr-002-2026b.pdf"
```

The desktop app resolves pdf_url against the configured server address and opens the returned file.

### Guide search

**GET /api/guides?query=after%20hours&on=2026-11-20**

This shows the local SQLite results. PostgreSQL search can produce a different order or different matches. The UI should display the returned list and use guide_id to open an entry.

```json
[
  {
    "guide_id": "GUIDE-103",
    "version": "1.0",
    "title": "After-hours support",
    "status": "published",
    "effective_from": "2026-10-01",
    "effective_until": null,
    "updated": null,
    "snippet": "After-hours support Check the agreement The Service Desk is staffed from 08:00 to 16:00 on weekdays in Europe/Helsinki. The current customer agreement determine\u2026"
  },
  {
    "guide_id": "GUIDE-101",
    "version": "2.0",
    "title": "Loan device policy",
    "status": "published",
    "effective_from": "2026-11-16",
    "effective_until": null,
    "updated": null,
    "snippet": "\u2026he current pickup point is Office B. Standard pickup hours are Monday to Friday, 08:00\u201316:00 Europe/Helsinki time. The duty technician can confirm a separate ha\u2026"
  },
  {
    "guide_id": "GUIDE-105",
    "version": "1.0",
    "title": "Ticket priority and handover",
    "status": "published",
    "effective_from": "2026-10-20",
    "effective_until": null,
    "updated": null,
    "snippet": "\u2026ice is available. Use the customer agreement and the after-hours procedure to choose the next owner. Close the handover Record actions already taken, the next a\u2026"
  }
]
```

### Guide details

**GET /api/guides/GUIDE-103?on=2026-11-20**

Render content_md as Markdown. Some guides use links such as guide:GUIDE-103, which the desktop app can resolve to the matching guide detail endpoint.

```json
{
  "guide_id": "GUIDE-103",
  "version": "1.0",
  "title": "After-hours support",
  "status": "published",
  "effective_from": "2026-10-01",
  "effective_until": null,
  "updated": null,
  "content_md": "# After-hours support\n\n## Check the agreement\nThe Service Desk is staffed from 08:00 to 16:00 on weekdays in Europe/Helsinki. The current customer agreement determines which requests qualify for duty technician handling.\n\n## Escalate eligible cases\nUse the internal duty queue. Include the customer ID, device ID if applicable, current impact, callback details and checks already completed. Record who accepted the handover. If the contract directs the case to the next business day, leave a handover note.\n",
  "as_of": "2026-11-20",
  "other_versions": []
}
```

### Ticket without a laptop

**GET /api/tickets/HD-210**

Account and sign-in tickets have no laptop. `device_id` and `laptop` are null, and the customer is still present.

```json
{
  "ticket_id": "HD-210",
  "customer_id": "CUST-003",
  "device_id": null,
  "opened_at": "2026-11-03T10:10:00+02:00",
  "title": "Sign-in problem after a phone change",
  "status": "resolved",
  "description": "Employee could not use their previous authentication method.",
  "resolution": "Transferred the case to the account support team, which restored access after identity verification.",
  "customer": {
    "customer_id": "CUST-003",
    "organisation_name": "Harbour Room Events",
    "support_email": "it@harbourroom.example",
    "site": "Event Office"
  },
  "laptop": null
}
```

### Open ticket without a resolution

**GET /api/tickets/HD-230**

```json
{
  "ticket_id": "HD-230",
  "customer_id": "CUST-002",
  "device_id": "LT-1042",
  "opened_at": "2026-11-20T17:30:00+02:00",
  "title": "Laptop fails on Friday evening",
  "status": "open",
  "description": "Laptop stays off with an approved charger connected directly. Customer needs a loan laptop for Monday morning. No loan unit has been allocated.",
  "resolution": null,
  "customer": {
    "customer_id": "CUST-002",
    "organisation_name": "West Quay Accounting",
    "support_email": "it@westquay.example",
    "site": "Central Office"
  },
  "laptop": {
    "device_id": "LT-1042",
    "customer_id": "CUST-002",
    "manufacturer": "Dell",
    "model": "Latitude 5450",
    "serial_number": "EI-SAMPLE-1042",
    "operating_system": "Windows 11 Pro",
    "site": "Central Office",
    "status": "in_repair"
  }
}
```

### No agreement in force

**GET /api/customers/CUST-003/agreements/in-force?on=2026-02-01** returns HTTP 404 because CUST-003's agreement starts on 1 March 2026.

```json
{
  "detail": "No agreement in force for CUST-003 on 2026-02-01"
}
```

For the same date, **GET /api/customers/CUST-003?on=2026-02-01** returns HTTP 200 with `"agreement_in_force": null` and the agreement listed with `"in_force": false`.

### Guide version history

**GET /api/guides/GUIDE-101/versions**

Lists every version, including archived and draft ones. Label drafts clearly, because they never take effect.

```json
[
  {
    "guide_id": "GUIDE-101",
    "version": "1.0",
    "title": "Loan device policy",
    "status": "archived",
    "effective_from": "2026-01-01",
    "effective_until": "2026-11-15",
    "updated": null
  },
  {
    "guide_id": "GUIDE-101",
    "version": "2.0",
    "title": "Loan device policy",
    "status": "published",
    "effective_from": "2026-11-16",
    "effective_until": null,
    "updated": null
  },
  {
    "guide_id": "GUIDE-101",
    "version": "3.0",
    "title": "Loan device policy",
    "status": "draft",
    "effective_from": null,
    "effective_until": null,
    "updated": "2026-11-19"
  }
]
```

### Empty search and unknown laptop

**GET /api/laptops?query=LT-0000** returns HTTP 200 with an empty list.

```json
[]
```

**GET /api/laptops/LT-0000** returns HTTP 404.

```json
{"detail": "Laptop LT-0000 not found"}
```

### Validation error

**GET /api/customers/CUST-002?on=friday** returns HTTP 422. Here `detail` is a list, not a string.

```json
{
  "detail": [
    {
      "type": "date_from_datetime_parsing",
      "loc": [
        "query",
        "on"
      ],
      "msg": "Input should be a valid date or datetime, input is too short",
      "input": "friday",
      "ctx": {
        "error": "input is too short"
      }
    }
  ]
}
```

### Health

**GET /api/health** returns HTTP 200 when the API and the database work.

```json
{
  "status": "ok",
  "database": "ok"
}
```

If the database is unreachable, it returns HTTP 503:

```json
{"status": "degraded", "database": "down"}
```

## Walkthrough checklist (issue #3 acceptance)

- **LT-1042 and its owner:** `GET /api/laptops/LT-1042`. Show `device_id`, `manufacturer`, `model`, `status`, `site`, and the owner from `customer.customer_id` (CUST-002) and `customer.organisation_name` (West Quay Accounting). Load the ticket history from `GET /api/laptops/LT-1042/tickets`.
- **`[]` versus 404:** an empty search returns 200 with `[]`, so show "No results". An unknown ID returns 404 with `{"detail": ...}`, so show the message.
- **Ticket with `device_id: null`:** HD-210. Hide the laptop section, but still show `customer`.
- **PDF:** join `pdf_url` to the configured base URL, download the bytes and open the saved file (see "Opening an agreement PDF").

