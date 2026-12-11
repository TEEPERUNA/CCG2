import json
from pathlib import Path

from PySide6.QtCore import Qt, Slot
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

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "laptop_lt_1042.json"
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


class DevicesView(QWidget):
    def __init__(self) -> None:
        super().__init__()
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
        self.detail_values: dict[str, QLabel] = {}
        for key, label in DEVICE_FIELDS:
            value = QLabel()
            value.setTextFormat(Qt.TextFormat.PlainText)
            detail_form.addRow(label, value)
            self.detail_values[key] = value

        layout = QVBoxLayout(self)
        layout.addLayout(search_row)
        layout.addWidget(self.message)
        layout.addWidget(details)
        layout.addStretch()

    @Slot()
    def search(self) -> None:
        self.message.clear()
        for value in self.detail_values.values():
            value.clear()

        device_id = self.device_id_input.text().strip().upper()
        if not device_id:
            self.message.setText("Enter a device ID.")
            return

        try:
            laptop = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.message.setText("Could not load the demo device data.")
            return

        if device_id != laptop["device_id"]:
            self.message.setText(f"No device found for {device_id}.")
            return

        values = {**laptop, "owner": laptop["customer"]["organisation_name"]}
        for key, label in self.detail_values.items():
            label.setText(values[key])
