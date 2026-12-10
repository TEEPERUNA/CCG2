"""Write the small agreement PDFs used by the tests.

Run from backend/ after changing the text below: python tests/fixtures/make_agreement_pdfs.py
The section headings must match PDF_SECTIONS in scripts/seed_dev.py.
"""

from pathlib import Path

HERE = Path(__file__).parent

AGREEMENTS = {
    "agr-001-2026": [
        "AGR-001-2026 Aspen Print House (CUST-001)",
        "Support plan Standard, valid 2026-01-01 to 2026-12-31 (inclusive)",
        "Staffed support hours",
        "Weekdays 09:00-15:00 by phone and email.",
        "Loan laptop coverage",
        "Loan laptops are not part of this plan.",
        "After-hours handling",
        "Requests outside staffed hours wait for the next business day.",
    ],
    "agr-002-2026a": [
        "AGR-002-2026A Pinecone Legal (CUST-002)",
        "Support plan Business, valid 2026-01-01 to 2026-09-30 (inclusive)",
        "Staffed support hours",
        "Weekdays 08:00-16:00.",
        "Loan laptop coverage",
        "A loan laptop can be ordered for a fee.",
        "After-hours handling",
        "Urgent cases are logged and handled on the next business day.",
    ],
    "agr-002-2026b": [
        "AGR-002-2026B Pinecone Legal (CUST-002)",
        "Support plan Premium, valid 2026-10-01 to 2027-09-30 (inclusive)",
        "Staffed support hours",
        "Weekdays 08:00-17:00.",
        "Loan laptop coverage",
        "Includes one loan laptop while a company laptop is being repaired.",
        "After-hours handling",
        "An on-call technician takes urgent laptop failures in the evening and at weekends.",
    ],
    "agr-003-2026": [
        "AGR-003-2026 Lumen Catering (CUST-003)",
        "Support plan Business, valid 2026-03-01 to 2027-02-28 (inclusive)",
        "Staffed support hours",
        "Weekdays 08:00-16:00.",
        "Loan laptop coverage",
        "A loan laptop can be ordered for a fee.",
        "After-hours handling",
        "Urgent cases are logged and handled on the next business day.",
    ],
}


def pdf(lines: list[str]) -> bytes:
    """A one-page PDF with one line of Helvetica text per item."""
    esc = [s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for s in lines]
    text = "BT /F1 11 Tf 14 TL 50 790 Td " + " ".join(f"({s}) Tj T*" for s in esc) + " ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(text), text.encode("latin-1")),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (n, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    return bytes(out)


if __name__ == "__main__":
    for name, lines in AGREEMENTS.items():
        (HERE / "agreements" / f"{name}.pdf").write_bytes(pdf(lines))
