from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
)

from company_brain_client.api_client import (
    ApiClient,
    ApiConnectionError,
    ApiServerError,
)


class TicketLookupSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class TicketLookup(QRunnable):
    def __init__(self, api_client: ApiClient, ticket_id: str) -> None:
        super().__init__()
        self.api_client = api_client
        self.ticket_id = ticket_id
        self.signals = TicketLookupSignals()

    def run(self) -> None:
        try:
            ticket = self.api_client.get_ticket(self.ticket_id)
        except ApiConnectionError as error:
            self.signals.failed.emit(f"Connection error: {error}")
        except ApiServerError as error:
            self.signals.failed.emit(f"Server error: {error}")
        except Exception:
            self.signals.failed.emit("Server error: unexpected failure loading ticket.")
        else:
            self.signals.succeeded.emit(ticket)


class TicketDialog(QDialog):
    def __init__(
        self, api_client: ApiClient, ticket_id: str, parent=None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Ticket {ticket_id}")
        self.resize(540, 520)

        self.status_message = QLabel(f"Loading ticket {ticket_id}...")
        self.status_message.setWordWrap(True)

        self.ticket_values = {
            "Title": QLabel(),
            "Status": QLabel(),
            "Opened": QLabel(),
            "Customer": QLabel(),
            "Device": QLabel(),
        }
        for value in self.ticket_values.values():
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)

        details = QFormLayout()
        for label, value in self.ticket_values.items():
            details.addRow(label, value)

        self.description = QPlainTextEdit()
        self.description.setReadOnly(True)
        self.description.setPlaceholderText("Ticket description")
        self.resolution = QPlainTextEdit()
        self.resolution.setReadOnly(True)
        self.resolution.setPlaceholderText("Ticket resolution")

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.status_message)
        layout.addLayout(details)
        layout.addWidget(QLabel("Description"))
        layout.addWidget(self.description, stretch=1)
        layout.addWidget(QLabel("Resolution"))
        layout.addWidget(self.resolution, stretch=1)
        layout.addWidget(buttons)

        self.lookup = TicketLookup(api_client, ticket_id)
        self.lookup.signals.succeeded.connect(self._show_ticket)
        self.lookup.signals.failed.connect(self.status_message.setText)
        QThreadPool.globalInstance().start(self.lookup)

    def _show_ticket(self, ticket: object) -> None:
        if not isinstance(ticket, dict):
            self.status_message.setText("Server error: The API returned an invalid ticket.")
            return

        customer = ticket.get("customer")
        if not isinstance(customer, dict):
            self.status_message.setText("Server error: The API returned an invalid ticket.")
            return

        ticket_fields = (
            ("Title", ticket.get("title")),
            ("Status", ticket.get("status")),
            ("Opened", ticket.get("opened_at")),
        )
        customer_name = customer.get("organisation_name")
        customer_id = customer.get("customer_id")
        if (
            not all(isinstance(value, str) for _, value in ticket_fields)
            or not isinstance(customer_name, str)
            or not isinstance(customer_id, str)
        ):
            self.status_message.setText("Server error: The API returned an invalid ticket.")
            return

        device_id = ticket.get("device_id")
        laptop = ticket.get("laptop")
        if device_id is None or laptop is None:
            device_text = "No device associated"
        elif isinstance(laptop, dict) and isinstance(laptop.get("device_id"), str):
            device_text = laptop["device_id"]
        else:
            self.status_message.setText("Server error: The API returned invalid device details.")
            return

        description = ticket.get("description")
        if not isinstance(description, str):
            self.status_message.setText("Server error: The API returned an invalid ticket.")
            return
        resolution = ticket.get("resolution")
        if resolution is not None and not isinstance(resolution, str):
            self.status_message.setText("Server error: The API returned an invalid ticket.")
            return

        for label, value in ticket_fields:
            self.ticket_values[label].setText(value)
        self.ticket_values["Customer"].setText(f"{customer_name} ({customer_id})")
        self.ticket_values["Device"].setText(device_text)
        self.description.setPlainText(description or "No description provided.")
        self.resolution.setPlainText(
            resolution.strip() if resolution and resolution.strip() else "No resolution recorded."
        )
        self.status_message.clear()
