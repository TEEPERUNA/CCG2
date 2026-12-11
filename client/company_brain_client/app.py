import argparse
import os
import ssl
from pathlib import Path

import httpx
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QTabWidget, QVBoxLayout, QWidget

from company_brain_client.devices_view import DevicesView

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
            if self.url == f"{LAB_API_URL}/api/health" and self.lab_ca is not None:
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


class HealthWindow(QWidget):
    def __init__(self, api_url: str, lab_ca: Path | None = None) -> None:
        super().__init__()
        self.health_url = f"{api_url.rstrip('/')}/api/health"
        self.lab_ca = lab_ca
        self.setWindowTitle("Company Brain")
        self.setMinimumWidth(400)

        endpoint = QLabel(self.health_url)
        endpoint.setTextFormat(Qt.TextFormat.PlainText)
        endpoint.setWordWrap(True)
        self.status = QLabel("Ready to check the backend.")
        self.status.setWordWrap(True)
        self.check_button = QPushButton("Check server connection")
        self.check_button.clicked.connect(self.check_backend)

        navigation = QTabWidget()
        navigation.addTab(DevicesView(), "Devices")
        navigation.addTab(
            QLabel("Customer lookup is not available yet.", alignment=Qt.AlignmentFlag.AlignCenter),
            "Customers",
        )
        navigation.addTab(
            QLabel(
                "Support guide lookup is not available yet.", alignment=Qt.AlignmentFlag.AlignCenter
            ),
            "Support guides",
        )

        layout = QVBoxLayout(self)
        layout.addWidget(navigation, stretch=1)
        layout.addWidget(QLabel("Server connection"))
        layout.addWidget(endpoint)
        layout.addWidget(self.check_button)
        layout.addWidget(self.status)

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

    lab_ca = None
    if BUNDLED_LAB_CA.is_file():
        lab_ca = BUNDLED_LAB_CA
    elif args.lab:
        lab_ca = Path.home() / LAB_CA_NAME

    app = QApplication([])
    default_url = LAB_API_URL if lab_ca is not None else DEFAULT_API_URL
    api_url = LAB_API_URL if args.lab else os.getenv("COMPANY_BRAIN_API_URL", default_url)
    window = HealthWindow(api_url, lab_ca)
    window.show()
    if args.smoke_test:
        if lab_ca is None:
            parser.error("The packaged lab CA is missing.")
        ssl.create_default_context(cafile=str(lab_ca))
        devices = window.findChild(DevicesView)
        devices.device_id_input.setText("LT-1042")
        devices.search()
        if devices.detail_values["owner"].text() != "West Quay Accounting":
            parser.error("The packaged Devices demo data could not be loaded.")
        QTimer.singleShot(0, app.quit)
    elif lab_ca is not None:
        QTimer.singleShot(0, window.check_backend)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
