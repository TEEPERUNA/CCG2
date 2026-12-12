from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from company_brain_client.api_client import (
    ApiClient,
    ApiConnectionError,
    ApiServerError,
)
from company_brain_client.ticket_dialog import TicketDialog


class CustomerTaskSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class CustomerTask(QRunnable):
    def __init__(self, operation: Callable[[], object]) -> None:
        super().__init__()
        self.operation = operation
        self.signals = CustomerTaskSignals()

    def run(self) -> None:
        try:
            result = self.operation()
        except ApiConnectionError as error:
            self.signals.failed.emit(f"Connection error: {error}")
        except ApiServerError as error:
            self.signals.failed.emit(f"Server error: {error}")
        except Exception:
            self.signals.failed.emit("Server error: unexpected failure loading customer.")
        else:
            self.signals.succeeded.emit(result)


class CustomersView(QWidget):
    def __init__(self, api_url: str = "", ca_file=None) -> None:
        super().__init__()
        self.api_client = ApiClient(api_url or "http://127.0.0.1:8000", ca_file)
        self.request_generation = 0
        self.tasks: dict[int, CustomerTask] = {}

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Organisation name or customer ID")
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.search)
        self.search_input.returnPressed.connect(self.search)
        search_row = QHBoxLayout()
        search_row.addWidget(self.search_input, stretch=1)
        search_row.addWidget(self.search_button)

        self.status = QLabel("Search by organisation name or customer ID.")
        self.status.setWordWrap(True)

        self.results = QListWidget()
        self.results.itemActivated.connect(self._select_customer)
        self.open_customer_button = QPushButton("Open selected customer")
        self.open_customer_button.clicked.connect(self._open_selected_customer)
        results_group = QGroupBox("Search results")
        results_layout = QVBoxLayout(results_group)
        results_layout.addWidget(self.results)
        results_layout.addWidget(self.open_customer_button)

        self.customer_values = {
            "Organisation": QLabel(),
            "Customer ID": QLabel(),
            "Support email": QLabel(),
            "Site": QLabel(),
        }
        for value in self.customer_values.values():
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
        contact_group = QGroupBox("Customer and contact")
        contact_layout = QFormLayout(contact_group)
        for label, value in self.customer_values.items():
            contact_layout.addRow(label, value)

        self.laptops = QListWidget()
        self.agreements = QListWidget()
        self.tickets = QListWidget()
        self.tickets.itemActivated.connect(self._open_ticket_item)
        self.open_ticket_button = QPushButton("Open selected ticket")
        self.open_ticket_button.clicked.connect(self._open_selected_ticket)

        laptops_group = self._list_group("Registered laptops", self.laptops)
        agreements_group = self._list_group("Agreements", self.agreements)
        tickets_group = QGroupBox("Customer tickets")
        tickets_layout = QVBoxLayout(tickets_group)
        tickets_layout.addWidget(self.tickets)
        tickets_layout.addWidget(self.open_ticket_button)

        detail_content = QWidget()
        detail_layout = QVBoxLayout(detail_content)
        detail_layout.addWidget(contact_group)
        detail_layout.addWidget(laptops_group)
        detail_layout.addWidget(agreements_group)
        detail_layout.addWidget(tickets_group)
        detail_layout.addStretch()

        detail_scroll = QScrollArea()
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setWidget(detail_content)

        layout = QVBoxLayout(self)
        layout.addLayout(search_row)
        layout.addWidget(self.status)
        layout.addWidget(results_group)
        layout.addWidget(detail_scroll, stretch=1)

    @staticmethod
    def _list_group(title: str, items: QListWidget) -> QGroupBox:
        group = QGroupBox(title)
        layout = QVBoxLayout(group)
        layout.addWidget(items)
        return group

    def _start_request(
        self,
        operation: Callable[[], object],
        success_handler: Callable[[object], None],
        status_message: str,
    ) -> None:
        self.request_generation += 1
        generation = self.request_generation
        task = CustomerTask(operation)
        self.tasks[generation] = task
        task.signals.succeeded.connect(
            lambda result, g=generation: self._request_succeeded(result, g, success_handler)
        )
        task.signals.failed.connect(
            lambda message, g=generation: self._request_failed(message, g)
        )
        self.status.setText(status_message)
        self.search_button.setEnabled(False)
        QThreadPool.globalInstance().start(task)

    def _request_succeeded(
        self,
        result: object,
        generation: int,
        success_handler: Callable[[object], None],
    ) -> None:
        self.tasks.pop(generation, None)
        if generation != self.request_generation:
            return
        self.search_button.setEnabled(True)
        success_handler(result)

    def _request_failed(self, message: str, generation: int) -> None:
        self.tasks.pop(generation, None)
        if generation != self.request_generation:
            return
        self.search_button.setEnabled(True)
        self.status.setText(message)

    def search(self) -> None:
        query = self.search_input.text().strip()
        self.results.clear()
        self._clear_customer()
        self._start_request(
            lambda: self.api_client.search_customers(query),
            self._show_results,
            "Searching customers...",
        )

    def open_customer(self, customer_id: str) -> None:
        customer_id = customer_id.strip()
        self.search_input.setText(customer_id)
        self.results.clear()
        self._load_customer(customer_id)

    def _select_customer(self, item: QListWidgetItem) -> None:
        customer_id = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(customer_id, str):
            self._load_customer(customer_id)

    def _open_selected_customer(self) -> None:
        item = self.results.currentItem()
        if item is not None:
            self._select_customer(item)

    def _show_results(self, result: object) -> None:
        if not isinstance(result, list) or not all(
            isinstance(customer, dict)
            and isinstance(customer.get("customer_id"), str)
            and isinstance(customer.get("organisation_name"), str)
            for customer in result
        ):
            self.status.setText(
                "Server error: The API returned an invalid customer search response."
            )
            return

        for customer in result:
            item = QListWidgetItem(
                f"{customer['organisation_name']} ({customer['customer_id']})"
            )
            item.setData(Qt.ItemDataRole.UserRole, customer["customer_id"])
            self.results.addItem(item)

        self.status.setText(
            "Select a customer to view its details."
            if result
            else "No customers found."
        )

    def _load_customer(self, customer_id: str) -> None:
        self._clear_customer()
        self._start_request(
            lambda: self.api_client.get_customer(customer_id),
            self._show_customer,
            f"Loading customer {customer_id}...",
        )

    def _show_customer(self, result: object) -> None:
        if not isinstance(result, dict):
            self.status.setText("Server error: The API returned an invalid customer response.")
            return

        required_text = ("customer_id", "organisation_name", "support_email", "site")
        if not all(isinstance(result.get(key), str) for key in required_text):
            self.status.setText("Server error: The API returned an invalid customer response.")
            return

        laptops = result.get("laptops")
        agreements = result.get("agreements")
        tickets = result.get("tickets")
        if not all(
            isinstance(items, list) and all(isinstance(item, dict) for item in items)
            for items in (laptops, agreements, tickets)
        ):
            self.status.setText("Server error: The API returned invalid customer details.")
            return

        customer_fields = {
            "Organisation": result["organisation_name"],
            "Customer ID": result["customer_id"],
            "Support email": result["support_email"],
            "Site": result["site"],
        }
        if not self._populate_laptops(laptops):
            return
        if not self._populate_agreements(agreements, result.get("agreement_in_force")):
            return
        if not self._populate_tickets(tickets):
            return
        for label, value in customer_fields.items():
            self.customer_values[label].setText(value)
        self.status.setText(f"Customer details loaded for {result['organisation_name']}.")

    def _populate_laptops(self, laptops: list[dict]) -> bool:
        required = (
            "device_id",
            "manufacturer",
            "model",
            "serial_number",
            "operating_system",
            "site",
            "status",
        )
        if not all(
            all(isinstance(laptop.get(key), str) for key in required)
            for laptop in laptops
        ):
            self._clear_customer()
            self.status.setText("Server error: The API returned invalid laptop details.")
            return False

        for laptop in laptops:
            self.laptops.addItem(
                f"{laptop['device_id']} — {laptop['manufacturer']} {laptop['model']} "
                f"({laptop['serial_number']}) · {laptop['operating_system']} · "
                f"{laptop['site']} · {laptop['status']}"
            )
        if not laptops:
            self.laptops.addItem("No registered laptops.")
        return True

    def _populate_agreements(
        self, agreements: list[dict], current_agreement: object
    ) -> bool:
        required = ("agreement_id", "title", "support_plan", "valid_from", "valid_until")
        if not all(
            all(isinstance(agreement.get(key), str) for key in required)
            and isinstance(agreement.get("in_force"), bool)
            for agreement in agreements
        ):
            self._clear_customer()
            self.status.setText("Server error: The API returned invalid agreement details.")
            return False

        for agreement in agreements:
            state = "In force" if agreement["in_force"] else "Not in force"
            text = (
                f"{agreement['agreement_id']} — {agreement['title']} · "
                f"{agreement['support_plan']} · {agreement['valid_from']} to "
                f"{agreement['valid_until']} · {state}"
            )
            if (
                isinstance(current_agreement, dict)
                and current_agreement.get("agreement_id") == agreement["agreement_id"]
            ):
                terms = (
                    ("Staffed hours", current_agreement.get("staffed_hours")),
                    ("Loan laptop coverage", current_agreement.get("loan_laptop_coverage")),
                    ("After-hours handling", current_agreement.get("after_hours_handling")),
                )
                text += "\n" + "\n".join(
                    f"{label}: {value or 'Not specified'}" for label, value in terms
                )
            self.agreements.addItem(text)
        if not agreements:
            self.agreements.addItem("No agreements.")
        return True

    def _populate_tickets(self, tickets: list[dict]) -> bool:
        if not all(
            all(
                isinstance(ticket.get(key), str)
                for key in ("ticket_id", "title", "status", "opened_at")
            )
            and (
                ticket.get("device_id") is None
                or isinstance(ticket.get("device_id"), str)
            )
            for ticket in tickets
        ):
            self._clear_customer()
            self.status.setText("Server error: The API returned invalid ticket details.")
            return False

        for ticket in tickets:
            device_id = ticket.get("device_id")
            device_label = device_id or "No device"
            item = QListWidgetItem(
                f"{ticket['ticket_id']} — {ticket['title']} · {ticket['status']} "
                f"· {ticket['opened_at']} · {device_label}"
            )
            item.setData(Qt.ItemDataRole.UserRole, ticket["ticket_id"])
            self.tickets.addItem(item)
        if not tickets:
            self.tickets.addItem("No tickets.")
        return True

    def _clear_customer(self) -> None:
        for value in self.customer_values.values():
            value.clear()
        self.laptops.clear()
        self.agreements.clear()
        self.tickets.clear()

    def _open_ticket_item(self, item: QListWidgetItem) -> None:
        ticket_id = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(ticket_id, str):
            dialog = TicketDialog(self.api_client, ticket_id, self)
            try:
                dialog.exec()
            finally:
                dialog.deleteLater()

    def _open_selected_ticket(self) -> None:
        item = self.tickets.currentItem()
        if item is not None:
            self._open_ticket_item(item)
