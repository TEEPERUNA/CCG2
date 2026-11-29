# Company Brain API examples

Use these responses as mock data for the PySide6 screens. They come from the local FastAPI app seeded with the course sample data. The examples use 20 November 2026 so the agreement and guide selection stays consistent with the Friday-evening demo. In normal use, omit the date to use today in Europe/Helsinki.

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
    {"ticket_id": "HD-230", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-20T17:30:00", "title": "Laptop fails on Friday evening", "status": "open"},
    {"ticket_id": "HD-218", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-13T14:05:00", "title": "Laptop will not start", "status": "resolved"},
    {"ticket_id": "HD-214", "customer_id": "CUST-002", "device_id": "LT-1043", "opened_at": "2026-11-09T13:20:00", "title": "USB-C dock disconnects", "status": "resolved"}
  ]
}
```

### Laptop tickets

**GET /api/laptops/LT-1042/tickets**

```json
[
  {"ticket_id": "HD-230", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-20T17:30:00", "title": "Laptop fails on Friday evening", "status": "open"},
  {"ticket_id": "HD-218", "customer_id": "CUST-002", "device_id": "LT-1042", "opened_at": "2026-11-13T14:05:00", "title": "Laptop will not start", "status": "resolved"}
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
  "opened_at": "2026-11-13T14:05:00",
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

### Empty search and unknown laptop

**GET /api/laptops?query=LT-0000** returns HTTP 200 with an empty list.

```json
[]
```

**GET /api/laptops/LT-0000** returns HTTP 404.

```json
{"detail": "Laptop LT-0000 not found"}
```
