import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication, QLabel

from company_brain_client.customers_view import CustomersView


class CustomersViewAgreementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.application = QApplication.instance() or QApplication([])

    def test_agreement_row_shows_validity_and_opens_downloaded_pdf(self) -> None:
        view = CustomersView("https://example.test")
        view.api_client.download_agreement_pdf = Mock(return_value=b"%PDF-1.7\nexample")
        agreement = {
            "agreement_id": "AGR-002-2026B",
            "title": "Premium Support Agreement",
            "support_plan": "Premium",
            "valid_from": "2026-10-01",
            "valid_until": "2027-09-30",
            "in_force": True,
            "pdf_url": "/api/agreements/AGR-002-2026B/pdf",
        }
        opened_urls = []
        pool = Mock()
        pool.start.side_effect = lambda task: task.run()
        try:
            self.assertTrue(view._populate_agreements([agreement], agreement))
            row = view.agreements_layout.itemAt(0).widget()
            label = row.findChild(QLabel)
            self.assertIn("Premium Support Agreement", label.text())
            self.assertIn("Valid 2026-10-01 to 2027-09-30 · In force", label.text())
            self.assertIn("Loan laptop coverage: Not specified", label.text())

            with (
                patch(
                    "company_brain_client.customers_view.QThreadPool.globalInstance",
                    return_value=pool,
                ),
                patch(
                    "company_brain_client.customers_view.QDesktopServices.openUrl",
                    side_effect=lambda url: opened_urls.append(url) or True,
                ),
            ):
                view.agreement_pdf_buttons["AGR-002-2026B"].click()

            view.api_client.download_agreement_pdf.assert_called_once_with(
                "/api/agreements/AGR-002-2026B/pdf"
            )
            self.assertEqual(len(opened_urls), 1)
            pdf_path = Path(opened_urls[0].toLocalFile())
            self.assertEqual(pdf_path.read_bytes(), b"%PDF-1.7\nexample")
            self.assertEqual(view.status.text(), "Opened PDF for agreement AGR-002-2026B.")
        finally:
            for url in opened_urls:
                Path(url.toLocalFile()).unlink(missing_ok=True)
            view.close()


if __name__ == "__main__":
    unittest.main()
