"""Check a deployed API through Nginx (issue #8).

Usage (from backend/):
    python -m scripts.verify_deploy https://<nginx-address>
    python -m scripts.verify_deploy https://10.0.0.11 --insecure   # self-signed certificate

Exit code 0 = every check passed. Paste the output into the issue as the record of the result.
"""

import argparse
import sys
from datetime import datetime

import httpx

CHECKS: list[tuple[str, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append(("PASS" if ok else "FAIL", f"{name}{f' ({detail})' if detail else ''}"))


def run(base: str, verify: bool) -> int:
    with httpx.Client(base_url=base.rstrip("/"), verify=verify, timeout=10) as c:
        h = c.get("/api/health")
        check(
            "GET /api/health -> 200, database ok",
            h.status_code == 200 and h.json().get("database") == "ok",
            f"{h.status_code} {h.text[:80]}",
        )

        r = c.get("/api/laptops/LT-1042")
        lt = r.json() if r.status_code == 200 else {}
        cust = lt.get("customer") or {}
        check("GET /api/laptops/LT-1042 -> 200", r.status_code == 200, str(r.status_code))
        check(
            "owner is CUST-002", cust.get("customer_id") == "CUST-002", str(cust.get("customer_id"))
        )
        check(
            "owner is West Quay Accounting",
            cust.get("organisation_name") == "West Quay Accounting",
            str(cust.get("organisation_name")),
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
        check(
            "laptop has the agreed fields",
            fields <= lt.keys(),
            ", ".join(sorted(fields - lt.keys())),
        )

        r = c.get("/api/laptops/LT-1042/tickets")
        ts = r.json() if r.status_code == 200 else []
        ids = [t.get("ticket_id") for t in ts]
        check("GET /api/laptops/LT-1042/tickets -> 200", r.status_code == 200, str(r.status_code))
        check("ticket list includes HD-218", "HD-218" in ids, ", ".join(map(str, ids)))
        try:
            offsets_ok = all(
                datetime.fromisoformat(t["opened_at"]).utcoffset() is not None for t in ts
            )
        except (KeyError, ValueError):
            offsets_ok = False
        check("opened_at has a time-zone offset", bool(ts) and offsets_ok)

        r = c.get("/api/laptops/LT-0000")
        check(
            "unknown laptop -> 404 with detail",
            r.status_code == 404 and "detail" in r.json(),
            str(r.status_code),
        )

    for status, text in CHECKS:
        print(f"{status}  {text}")
    failed = sum(s == "FAIL" for s, _ in CHECKS)
    print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} checks passed against {base}")
    return 1 if failed else 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base_url", help="Nginx address, e.g. https://10.0.0.11")
    ap.add_argument("--insecure", action="store_true", help="accept a self-signed TLS certificate")
    a = ap.parse_args()
    try:
        sys.exit(run(a.base_url, verify=not a.insecure))
    except httpx.RequestError as ex:
        sys.exit(f"Cannot reach {a.base_url}: {ex}")


if __name__ == "__main__":
    main()
