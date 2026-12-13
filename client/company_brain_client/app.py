import argparse
import os
import ssl
from pathlib import Path

import httpx
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QKeySequence, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from company_brain_client.customers_view import CustomersView
from company_brain_client.devices_view import DevicesView
from company_brain_client.guides_view import GuidesView

DEFAULT_API_URL = "http://127.0.0.1:8000"
LAB_API_URL = "https://vamk.net:33004"
LAB_CA_NAME = "company-brain-ca.crt"
BUNDLED_LAB_CA = Path(__file__).with_name(LAB_CA_NAME)


class HealthCheckSignals(QObject):
    completed = Signal(str)


class HealthCheck(QRunnable):
    def __init__(self, url: str, lab_ca: Path | None = None) -> None:
        super().__init__()
        self.url = url
        self.lab_ca = lab_ca
        self.signals = HealthCheckSignals()

    def run(self) -> None:
        try:
            verify = True
            if self.url.startswith("https://") and self.lab_ca is not None:
                verify = ssl.create_default_context(cafile=str(self.lab_ca))
            response = httpx.get(self.url, timeout=5.0, verify=verify)
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPStatusError as error:
            status = f"Backend reported HTTP {error.response.status_code}."
        except (httpx.RequestError, httpx.InvalidURL):
            status = "Could not reach the backend. Check the server address and try again."
        except OSError:
            status = "Could not load the CA certificate. Check the certificate file."
        except ValueError:
            status = "The backend returned an invalid health response."
        else:
            if (
                isinstance(payload, dict)
                and payload.get("status") == payload.get("database") == "ok"
            ):
                status = "Backend and database are reachable."
            else:
                status = "The backend did not report a healthy database."

        self.signals.completed.emit(status)


class HealthWindow(QMainWindow):
    def __init__(self, api_url: str, lab_ca: Path | None = None) -> None:
        super().__init__()
        self.health_url = f"{api_url.rstrip('/')}/api/health"
        self.lab_ca = lab_ca
        self.setWindowTitle("Company Brain")

        endpoint = QLabel(self.health_url)
        endpoint.setTextFormat(Qt.TextFormat.PlainText)
        endpoint.setWordWrap(True)
        self.status = QLabel("Ready to check the backend.")
        self.status.setWordWrap(True)
        self.check_button = QPushButton("Check server connection")
        self.check_button.clicked.connect(self.check_backend)

        self.pages = QStackedWidget()
        self.devices_view = DevicesView(api_url, lab_ca)
        self.customers_view = CustomersView(api_url, lab_ca)
        self.guides_view = GuidesView(api_url, lab_ca)
        self.devices_view.customer_requested.connect(self.open_customer)

        devices_page = QScrollArea()
        devices_page.setWidgetResizable(True)
        devices_page.setFrameShape(QFrame.Shape.NoFrame)
        devices_page.setWidget(self.devices_view)

        sidebar = QWidget()
        sidebar.setObjectName("navigation")
        sidebar.setStyleSheet("""
            QWidget#navigation { background: #162a3d; }
            QPushButton {
                background: transparent;
                color: #f0f5f9;
                border: 2px solid transparent;
                border-radius: 6px;
                padding: 8px 10px;
                text-align: left;
            }
            QPushButton:hover { background: #244159; }
            QPushButton:checked { background: #315671; font-weight: bold; }
            QPushButton:focus { border-color: #9dc8eb; }
        """)
        self.nav_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, sidebar)
        self.nav_layout.setContentsMargins(10, 10, 10, 10)
        self.nav_buttons = QButtonGroup(self)
        for title, page in (
            ("Devices", devices_page),
            ("Customers", self.customers_view),
            ("Support guides", self.guides_view),
        ):
            index = self.pages.addWidget(page)
            button = QPushButton(title)
            button.setCheckable(True)
            self.nav_buttons.addButton(button, index)
            self.nav_layout.addWidget(button)
        self.nav_layout.addStretch()
        self.nav_buttons.button(0).setChecked(True)
        self.nav_buttons.idClicked.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(self._select_page)

        self.page_heading = QLabel("Devices")
        heading_font = self.page_heading.font()
        heading_font.setPointSize(19)
        heading_font.setBold(True)
        self.page_heading.setFont(heading_font)

        connection_details = QVBoxLayout()
        connection_details.setSpacing(2)
        connection_details.addWidget(QLabel("Server connection"))
        connection_details.addWidget(endpoint)
        connection_details.addWidget(self.status)
        connection = QHBoxLayout()
        connection.addLayout(connection_details, stretch=1)
        connection.addWidget(self.check_button)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 12, 16, 12)
        content_layout.addWidget(self.page_heading)
        content_layout.addWidget(self.pages, stretch=1)
        content_layout.addLayout(connection)

        central_widget = QWidget()
        self.window_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, central_widget)
        # A wide layout's minimum must not prevent resizing to the compact layout.
        self.window_layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.window_layout.setContentsMargins(0, 0, 0, 0)
        self.window_layout.setSpacing(0)
        self.window_layout.addWidget(sidebar)
        self.window_layout.addWidget(content, stretch=1)
        self.setCentralWidget(central_widget)
        self.setMinimumSize(560, 480)
        self.resize(1060, 740)

        self.maximize_shortcut = QShortcut(QKeySequence("F11"), self)
        self.maximize_shortcut.activated.connect(self._toggle_maximized)

    def resizeEvent(self, event: QResizeEvent) -> None:
        compact = event.size().width() < 900
        direction = (
            QBoxLayout.Direction.TopToBottom if compact else QBoxLayout.Direction.LeftToRight
        )
        if self.window_layout.direction() != direction:
            if compact:
                self.page_heading.setContentsMargins(0, 8, 0, 6)
            else:
                self.page_heading.setContentsMargins(0, 0, 0, 0)
            self.nav_layout.setDirection(
                QBoxLayout.Direction.LeftToRight if compact else QBoxLayout.Direction.TopToBottom
            )
            self.nav_layout.activate()
            self.window_layout.setDirection(direction)
            self.window_layout.activate()
        super().resizeEvent(event)

    @Slot(int)
    def _select_page(self, index: int) -> None:
        button = self.nav_buttons.button(index)
        button.setChecked(True)
        self.page_heading.setText(button.text())

    @Slot()
    def _toggle_maximized(self) -> None:
        if self.isMaximized() or self.isFullScreen():
            self.showNormal()
        else:
            self.showMaximized()

    @Slot(str)
    def open_customer(self, customer_id: str) -> None:
        self.pages.setCurrentWidget(self.customers_view)
        self.customers_view.open_customer(customer_id)

    @Slot()
    def check_backend(self) -> None:
        self.check_button.setEnabled(False)
        self.status.setText("Checking server connection…")
        check = HealthCheck(self.health_url, self.lab_ca)
        check.signals.completed.connect(self.show_result)
        QThreadPool.globalInstance().start(check)

    @Slot(str)
    def show_result(self, message: str) -> None:
        self.status.setText(message)
        self.check_button.setEnabled(True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Open the Company Brain desktop app.")
    parser.add_argument("--lab", action="store_true", help="Connect to the VAMK lab API.")
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    ca_override = os.getenv("COMPANY_BRAIN_CA_FILE")
    lab_ca = None
    if ca_override:
        lab_ca = Path(ca_override)
    elif BUNDLED_LAB_CA.is_file():
        lab_ca = BUNDLED_LAB_CA
    elif args.lab:
        lab_ca = Path.home() / LAB_CA_NAME

    app = QApplication([])
    default_url = LAB_API_URL if args.lab or lab_ca is not None else DEFAULT_API_URL
    api_url = os.getenv("COMPANY_BRAIN_API_URL") or default_url
    window = HealthWindow(api_url, lab_ca)
    window.show()
    if args.smoke_test:
        if lab_ca is None:
            parser.error("The packaged lab CA is missing.")
        ssl.create_default_context(cafile=str(lab_ca))
        QTimer.singleShot(0, app.quit)
    elif lab_ca is not None:
        QTimer.singleShot(0, window.check_backend)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
