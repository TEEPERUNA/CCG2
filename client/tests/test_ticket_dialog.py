import os
import unittest
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication

from company_brain_client.ticket_dialog import TicketDialog


class TicketDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.application = QApplication.instance() or QApplication([])

    def _create_dialog(self, ticket_id: str, ticket: dict) -> TicketDialog:
        api_client = Mock()
        api_client.get_ticket.return_value = ticket
        with patch("company_brain_client.ticket_dialog.QThreadPool.globalInstance") as pool:
            pool.return_value.start = Mock()
            dialog = TicketDialog(api_client, ticket_id)
        dialog._show_ticket(ticket)
        return dialog

    def test_ticket_shows_device_description_and_resolution(self) -> None:
        ticket = {
            "title": "Laptop issue",
            "status": "closed",
            "opened_at": "2026-11-13T14:05:00+02:00",
            "device_id": "LT-1042",
            "laptop": {"device_id": "LT-1042"},
            "description": "The laptop does not start.",
            "resolution": "Replaced the charger.",
            "customer": {
                "customer_id": "CUST-002",
                "organisation_name": "West Quay Accounting",
            },
        }

        dialog = self._create_dialog("HD-218", ticket)

        self.assertEqual(dialog.ticket_values["Device"].text(), "LT-1042")
        self.assertEqual(dialog.description.toPlainText(), "The laptop does not start.")
        self.assertEqual(dialog.resolution.toPlainText(), "Replaced the charger.")
        self.assertEqual(dialog.status_message.text(), "")
        dialog.close()

    def test_ticket_without_device_or_resolution_shows_fallbacks(self) -> None:
        ticket = {
            "title": "Account request",
            "status": "open",
            "opened_at": "2026-11-13T14:05:00+02:00",
            "device_id": None,
            "laptop": None,
            "description": "Access is required.",
            "customer": {
                "customer_id": "CUST-003",
                "organisation_name": "Customer Three",
            },
        }

        dialog = self._create_dialog("HD-210", ticket)

        self.assertEqual(dialog.ticket_values["Device"].text(), "No device associated")
        self.assertEqual(dialog.description.toPlainText(), "Access is required.")
        self.assertEqual(dialog.resolution.toPlainText(), "No resolution recorded.")
        dialog.close()
