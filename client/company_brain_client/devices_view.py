from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from company_brain_client.api_client import (
    ApiClient,
    ApiConnectionError,
    ApiServerError,
    LaptopNotFoundError,
)

DEVICE_FIELDS = (
    ("device_id", "Device ID"),
    ("manufacturer", "Manufacturer"),
    ("model", "Model"),
    ("serial_number", "Serial number"),
    ("operating_system", "OS"),
    ("site", "Site"),
    ("status", "Status"),
    ("owner", "Owner"),
)


class LookupSignals(QObject):
    found = Signal(object)
    not_found = Signal(str)
    connection_error = Signal(str)
    server_error = Signal(str)


class DeviceLookup(QRunnable):
    def __init__(self, api_client: ApiClient, device_id: str) -> None:
        super().__init__()
        self.api_client = api_client
        self.device_id = device_id
        self.signals = LookupSignals()

    def run(self) -> None:
        try:
            laptop = self.api_client.get_laptop(self.device_id)
        except LaptopNotFoundError:
            self.signals.not_found.emit("Laptop not found.")
        except ApiConnectionError as error:
            self.signals.connection_error.emit(f"Connection error: {error}")
        except ApiServerError as error:
            self.signals.server_error.emit(f"Server error: {error}")
        except Exception:
            # Never leave the view stuck on "Loading laptop..." if something unexpected happens.
            self.signals.server_error.emit("Server error: unexpected failure during lookup.")
        else:
            self.signals.found.emit(laptop)


class DevicesView(QWidget):
    customer_requested = Signal(str)

    def __init__(self, api_url: str = "", ca_file=None) -> None:
        super().__init__()
        self.api_client = ApiClient(api_url or "http://127.0.0.1:8000", ca_file)
        self.lookup_generation = 0
        self.lookups: dict[int, DeviceLookup] = {}
        self.owner_customer_id: str | None = None
        self.device_id_input = QLineEdit()
        device_id_label = QLabel("Device ID")
        device_id_label.setBuddy(self.device_id_input)
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.search)
        self.device_id_input.returnPressed.connect(self.search)

        search_row = QHBoxLayout()
        search_row.addWidget(device_id_label)
        search_row.addWidget(self.device_id_input, stretch=1)
        search_row.addWidget(self.search_button)

        self.message = QLabel()
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setWordWrap(True)

        details = QGroupBox("Device details")
        detail_form = QFormLayout(details)
        detail_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.owner_button = QPushButton()
        self.owner_button.setFlat(True)
        self.owner_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.owner_button.setToolTip("Open customer record")
        self.owner_button.setEnabled(False)
        self.owner_button.clicked.connect(self._open_customer)
        self.detail_values: dict[str, QLabel | QPushButton] = {}
        for key, label in DEVICE_FIELDS:
            value = self.owner_button if key == "owner" else QLabel()
            if isinstance(value, QLabel):
                value.setTextFormat(Qt.TextFormat.PlainText)
                value.setWordWrap(True)
            detail_form.addRow(label, value)
            self.detail_values[key] = value

        layout = QVBoxLayout(self)
        layout.addLayout(search_row)
        layout.addWidget(self.message)
        layout.addWidget(details)
        layout.addStretch()

    @Slot()
    def search(self) -> None:
        self.lookup_generation += 1
        generation = self.lookup_generation
        self.search_button.setEnabled(True)
        self.message.clear()
        for value in self.detail_values.values():
            value.setText("")
        self.owner_customer_id = None
        self.owner_button.setEnabled(False)

        device_id = self.device_id_input.text().strip().upper()
        if not device_id:
            self.message.setText("Enter a device ID.")
            return

        self.search_button.setEnabled(False)
        self.message.setText("Loading laptop...")
        lookup = DeviceLookup(self.api_client, device_id)
        self.lookups[generation] = lookup
        lookup.signals.found.connect(lambda laptop, g=generation: self.show_laptop(laptop, g))
        lookup.signals.not_found.connect(lambda message, g=generation: self.show_error(message, g))
        lookup.signals.connection_error.connect(
            lambda message, g=generation: self.show_error(message, g)
        )
        lookup.signals.server_error.connect(
            lambda message, g=generation: self.show_error(message, g)
        )
        QThreadPool.globalInstance().start(lookup)

    @Slot(object, int)
    def show_laptop(self, laptop: dict, generation: int) -> None:
        self.lookups.pop(generation, None)
        if generation != self.lookup_generation:
            return
        try:
            customer = laptop["customer"]
            if not isinstance(customer, dict):
                raise TypeError("Laptop customer must be an object")
            fields = {**laptop, "owner": customer["organisation_name"]}
            values = {key: fields[key] for key in self.detail_values}
            customer_id = customer["customer_id"]
            if not isinstance(customer_id, str) or not all(
                isinstance(value, str) for value in values.values()
            ):
                raise TypeError("Laptop details must be strings")
        except (KeyError, TypeError):
            self.show_error(
                "Server error: The API returned an invalid laptop response.", generation
            )
            return
        for key, label in self.detail_values.items():
            label.setText(values[key])
        self.owner_customer_id = customer_id
        self.owner_button.setEnabled(True)
        self.message.clear()
        self.search_button.setEnabled(True)

    @Slot()
    def _open_customer(self) -> None:
        if self.owner_customer_id is not None:
            self.customer_requested.emit(self.owner_customer_id)

    @Slot(str, int)
    def show_error(self, message: str, generation: int) -> None:
        self.lookups.pop(generation, None)
        if generation != self.lookup_generation:
            return
        self.message.setText(message)
        self.search_button.setEnabled(True)
