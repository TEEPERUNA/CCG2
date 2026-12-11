"""Verify a running API against the acceptance checks of issues #8, #14 and #16.

Usage (from backend/):
    python -m scripts.verify_deploy https://<nginx-address> --insecure   # deployed, self-signed TLS
    python -m scripts.verify_deploy http://127.0.0.1:8000                 # local API on PostgreSQL
    python -m scripts.verify_deploy <url> --issue 14                      # only one issue

The output is a Markdown checklist: paste each issue's section into that issue as the result.
Exit code 0 = every check passed.
"""

import argparse
import io
import sys
from datetime import UTC, datetime

import httpx

ISSUES = {
    8: "Verify deployed laptop lookup and ticket history",
    14: "Verify customer, ticket, and agreement endpoints on PostgreSQL",
    16: "Verify current-guide search on PostgreSQL",
}


class Report:
    def __init__(self) -> None:
        self.rows: dict[int, list[tuple[bool, str]]] = {}

    def check(self, issue: int, name: str, ok: bool, detail: object = "") -> bool:
        text = f"{name} — {detail}" if detail not in ("", None) else name
        self.rows.setdefault(issue, []).append((bool(ok), text))
        return bool(ok)

    def failed(self) -> int:
        return sum(not ok for rows in self.rows.values() for ok, _ in rows)


def _json(r: httpx.Response):
    try:
        return r.json()
    except ValueError:
        return None


def _dict(r: httpx.Response) -> dict:
    """The JSON object of a response, or {} for HTML, a list or no body (never raises)."""
    j = _json(r)
    return j if isinstance(j, dict) else {}


def _list(r: httpx.Response) -> list[dict] | None:
    """The JSON list of a successful response, or None if the request failed or is not a list.

    A failed request must fail its check: treating it as "no results" would let a broken search
    pass checks such as "no drafts".
    """
    j = _json(r) if r.status_code == 200 else None
    if isinstance(j, list) and all(isinstance(x, dict) for x in j):
        return j
    return None


def _why(r: httpx.Response) -> str:
    kind = "HTML" if "html" in r.headers.get("content-type", "") else "not a JSON list"
    return f"HTTP {r.status_code}" if r.status_code != 200 else f"HTTP 200 but {kind}"


def issue_8(c: httpx.Client, rep: Report) -> None:
    i = 8
    h = c.get("/api/health")
    rep.check(
        i,
        "`GET /api/health` → 200, database ok",
        h.status_code == 200 and _dict(h).get("database") == "ok",
        f"{h.status_code} {h.text[:60]}",
    )

    r = c.get("/api/laptops/LT-1042")
    lt = _dict(r) if r.status_code == 200 else {}
    cust = (lt or {}).get("customer") or {}
    rep.check(i, "`GET /api/laptops/LT-1042` → 200", r.status_code == 200, r.status_code)
    rep.check(
        i,
        "owner is CUST-002 West Quay Accounting",
        cust.get("customer_id") == "CUST-002"
        and cust.get("organisation_name") == "West Quay Accounting",
        f"{cust.get('customer_id')} {cust.get('organisation_name')}",
    )
    fields = {
        "device_id",
        "customer_id",
        "manufacturer",
        "model",
        "serial_number",
        "operating_system",
        "site",
        "status",
        "customer",
    }
    missing = fields - set(lt or {})
    rep.check(
        i,
        "laptop has the fields agreed in #3",
        not missing,
        ", ".join(sorted(missing)) or "all present",
    )

    r = c.get("/api/laptops/LT-1042/tickets")
    ts = _list(r) or []
    ids = [t.get("ticket_id") for t in ts]
    rep.check(i, "`GET /api/laptops/LT-1042/tickets` → 200", r.status_code == 200, r.status_code)
    rep.check(i, "ticket list includes HD-218", "HD-218" in ids, ", ".join(map(str, ids)))
    try:
        tz_ok = bool(ts) and all(
            datetime.fromisoformat(t["opened_at"]).utcoffset() is not None for t in ts
        )
    except (KeyError, ValueError, TypeError):
        tz_ok = False
    rep.check(i, "`opened_at` has a time-zone offset", tz_ok, ts[0].get("opened_at") if ts else "")

    r = c.get("/api/laptops/LT-0000")
    rep.check(
        i,
        "unknown laptop → 404 with `detail`",
        r.status_code == 404 and "detail" in _dict(r),
        r.status_code,
    )


def issue_14(c: httpx.Client, rep: Report) -> None:
    i = 14
    for q in ("West Quay Accounting", "CUST-002"):
        r = c.get("/api/customers", params={"query": q})
        ids = [x.get("customer_id") for x in _list(r) or []]
        rep.check(
            i,
            f"customer search `{q}` finds CUST-002",
            r.status_code == 200 and ids == ["CUST-002"],
            f"{r.status_code} {ids}",
        )

    r = c.get("/api/customers/CUST-002", params={"on": "2026-11-20"})
    cu = _dict(r)
    counts = {k: len(cu.get(k) or []) for k in ("laptops", "agreements", "tickets")}
    rep.check(
        i,
        "customer record has laptops, agreements and tickets",
        r.status_code == 200 and all(counts.values()),
        counts,
    )

    r = c.get("/api/tickets/HD-218")
    t = _dict(r)
    rep.check(
        i,
        "HD-218 is linked to laptop LT-1042",
        r.status_code == 200
        and t.get("device_id") == "LT-1042"
        and (t.get("laptop") or {}).get("device_id") == "LT-1042",
        f"{r.status_code} device_id={t.get('device_id')}",
    )
    r = c.get("/api/tickets/HD-210")
    t = _dict(r)
    rep.check(
        i,
        "HD-210 has `device_id: null` and `laptop: null`",
        r.status_code == 200
        and "device_id" in t
        and t["device_id"] is None
        and t.get("laptop") is None,
        f"{r.status_code} device_id={t.get('device_id')!r}",
    )

    for day, agr, plan in (
        ("2026-09-30", "AGR-002-2026A", "Business"),
        ("2026-10-01", "AGR-002-2026B", "Premium"),
    ):
        r = c.get("/api/customers/CUST-002/agreements/in-force", params={"on": day})
        a = _dict(r)
        rep.check(
            i,
            f"{day} selects {plan} ({agr})",
            r.status_code == 200 and a.get("agreement_id") == agr and a.get("support_plan") == plan,
            f"{r.status_code} {a.get('agreement_id')} {a.get('support_plan')}",
        )

    r = c.get("/api/agreements/AGR-002-2026B/pdf")
    ok_pdf, detail = False, f"{r.status_code} {r.headers.get('content-type')}"
    if r.status_code == 200 and r.headers.get("content-type", "").startswith("application/pdf"):
        try:
            from pypdf import PdfReader

            text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
            ok_pdf = "AGR-002-2026B" in text and "Premium" in text
            detail += f", {len(r.content):,} bytes, opens and mentions AGR-002-2026B"
        except Exception as ex:  # noqa: BLE001
            detail += f", cannot be opened: {ex!s:.80}"
    rep.check(i, "Premium PDF downloads and opens", ok_pdf, detail)


DRAFT_QUERIES = (
    "after hours",
    "loan",
    "pickup",
    "Office C",
)  # "Office C" is only in the v3.0 draft


def check_no_drafts(c: httpx.Client, rep: Report, i: int = 16) -> None:
    """Fails if any search returns a draft OR any search request itself fails.

    An empty list from a successful (HTTP 200) search still passes.
    """
    drafts, failed = [], []
    for q in DRAFT_QUERIES:
        r = c.get("/api/guides", params={"query": q})
        hits = _list(r)
        if hits is None:
            failed.append(f"`{q}`: {_why(r)}")
            continue
        drafts += [
            f"`{q}`: {h.get('guide_id')} v{h.get('version')}"
            for h in hits
            if h.get("status") == "draft"
        ]
    rep.check(
        i,
        "ordinary search returns no drafts (also for `Office C`, which only the draft mentions)",
        not drafts and not failed,
        "; ".join(failed + drafts) or f"{len(DRAFT_QUERIES)} searches OK, none returned a draft",
    )


def issue_16(c: httpx.Client, rep: Report) -> None:
    i = 16
    r = c.get("/api/guides", params={"query": "after hours"})
    hits = _list(r)
    rep.check(
        i,
        "search `after hours` finds GUIDE-103",
        hits is not None and "GUIDE-103" in [h.get("guide_id") for h in hits],
        _why(r)
        if hits is None
        else ", ".join(f"{h.get('guide_id')} v{h.get('version')}" for h in hits),
    )
    check_no_drafts(c, rep, i)

    r = c.get("/api/guides/GUIDE-103")
    g = _dict(r)
    md = g.get("content_md") or ""
    rep.check(
        i,
        "GUIDE-103 detail → 200 with Markdown `content_md`",
        r.status_code == 200 and md.startswith("# After-hours support") and "## " in md,
        f"{r.status_code}, {len(md)} chars, status {g.get('status')}",
    )

    r = c.get("/api/guides/GUIDE-101")
    g = _dict(r)
    md = g.get("content_md") or ""
    rep.check(
        i,
        "non-ASCII text survives the database (UTF-8): `08:00–16:00`",
        r.status_code == 200 and "08:00–16:00" in md,
        "ok" if "08:00–16:00" in md else "en dash missing or garbled",
    )
    rep.check(
        i,
        "GUIDE-101 after-hours link points to `guide:GUIDE-103`",
        r.status_code == 200 and "(guide:GUIDE-103)" in md and ".md)" not in md,
        f"{r.status_code}, version {g.get('version')} ({g.get('status')})",
    )


def run(
    base: str, verify: bool, only: list[int], transport: httpx.BaseTransport | None = None
) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows console / redirect to a file
    rep = Report()
    with httpx.Client(
        base_url=base.rstrip("/"), verify=verify, timeout=15, transport=transport
    ) as c:
        for n, fn in ((8, issue_8), (14, issue_14), (16, issue_16)):
            if not only or n in only:
                fn(c, rep)
    stamp = datetime.now(UTC).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    for n, rows in rep.rows.items():
        passed = sum(ok for ok, _ in rows)
        print(f"\n### #{n} {ISSUES[n]}: {passed}/{len(rows)} passed")
        print(f"Run `python -m scripts.verify_deploy {base}` on {stamp}\n")
        for ok, text in rows:
            print(f"- [{'x' if ok else ' '}] {'' if ok else '**FAIL** '}{text}")
    print(f"\nTotal: {rep.failed()} failed")
    return 1 if rep.failed() else 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "base_url", help="API base URL, e.g. https://10.0.3.104 or http://127.0.0.1:8000"
    )
    ap.add_argument("--insecure", action="store_true", help="accept a self-signed TLS certificate")
    ap.add_argument(
        "--issue", type=int, action="append", choices=sorted(ISSUES), help="only this issue"
    )
    a = ap.parse_args()
    try:
        sys.exit(run(a.base_url, verify=not a.insecure, only=a.issue or []))
    except httpx.RequestError as ex:
        sys.exit(f"Cannot reach {a.base_url}: {ex}")


if __name__ == "__main__":
    main()
