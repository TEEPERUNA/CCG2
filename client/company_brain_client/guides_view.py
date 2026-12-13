from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QResizeEvent, QTextCursor
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from company_brain_client.api_client import (
    ApiClient,
    ApiConnectionError,
    ApiServerError,
)


class GuideTaskSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class GuideTask(QRunnable):
    def __init__(self, operation: Callable[[], object]) -> None:
        super().__init__()
        self.operation = operation
        self.signals = GuideTaskSignals()

    def run(self) -> None:
        try:
            result = self.operation()
        except ApiConnectionError as error:
            self.signals.failed.emit(f"Connection error: {error}")
        except ApiServerError as error:
            self.signals.failed.emit(f"Server error: {error}")
        except Exception:
            self.signals.failed.emit("Server error: unexpected failure loading guide.")
        else:
            self.signals.succeeded.emit(result)


class GuidesView(QWidget):
    def __init__(self, api_url: str = "", ca_file=None) -> None:
        super().__init__()
        self.api_client = ApiClient(api_url or "http://127.0.0.1:8000", ca_file)
        self.request_generation = 0
        self.tasks: dict[int, GuideTask] = {}

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search guides by keyword")
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.search)
        self.search_input.returnPressed.connect(self.search)
        search_row = QHBoxLayout()
        search_row.addWidget(self.search_input, stretch=1)
        search_row.addWidget(self.search_button)

        self.status = QLabel("Search for a guide by keyword.")
        self.status.setWordWrap(True)
        self.results = QListWidget()
        self.results.setWordWrap(True)
        self.results.setMinimumHeight(36)
        self.results.currentItemChanged.connect(self._select_result)
        result_group = QGroupBox("Search results")
        result_layout = QVBoxLayout(result_group)
        result_layout.addWidget(self.results)

        self.guide_heading = QLabel()
        self.guide_heading.setTextFormat(Qt.TextFormat.PlainText)
        self.guide_heading.setWordWrap(True)
        self.content = QTextBrowser()
        self.content.setOpenLinks(False)
        self.content.setOpenExternalLinks(False)
        self.content.anchorClicked.connect(self._open_link)
        detail_group = QWidget()
        detail_layout = QVBoxLayout(detail_group)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.addWidget(self.guide_heading)
        detail_layout.addWidget(self.content, stretch=1)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(result_group)
        self.splitter.addWidget(detail_group)
        self.splitter.setSizes([220, 680])
        self.splitter.setStretchFactor(1, 1)

        layout = QVBoxLayout(self)
        layout.addLayout(search_row)
        layout.addWidget(self.status)
        layout.addWidget(self.splitter, stretch=1)

    def resizeEvent(self, event: QResizeEvent) -> None:
        compact = event.size().width() < 640
        orientation = Qt.Orientation.Vertical if compact else Qt.Orientation.Horizontal
        if self.splitter.orientation() != orientation:
            self.splitter.setOrientation(orientation)
            if compact:
                # Leave room for the first result and give the remaining height to the reader.
                results_height = self.splitter.widget(0).minimumSizeHint().height()
                self.splitter.setSizes([results_height, self.splitter.height() - results_height])
            else:
                self.splitter.setSizes([220, 680])
        super().resizeEvent(event)

    def _start_task(
        self,
        operation: Callable[[], object],
        success_handler: Callable[[object], None],
        status_message: str,
    ) -> None:
        self.request_generation += 1
        generation = self.request_generation
        task = GuideTask(operation)
        self.tasks[generation] = task
        task.signals.succeeded.connect(
            lambda result, g=generation: self._task_succeeded(
                result, g, success_handler
            )
        )
        task.signals.failed.connect(
            lambda message, g=generation: self._task_failed(message, g)
        )
        self.status.setText(status_message)
        self.search_button.setEnabled(False)
        QThreadPool.globalInstance().start(task)

    def _task_succeeded(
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

    def _task_failed(self, message: str, generation: int) -> None:
        self.tasks.pop(generation, None)
        if generation != self.request_generation:
            return
        self.search_button.setEnabled(True)
        self.status.setText(message)

    def search(self) -> None:
        query = self.search_input.text().strip()
        self.results.clear()
        self.guide_heading.clear()
        self.content.clear()
        self._start_task(
            lambda: self.api_client.search_guides(query),
            self._show_results,
            "Searching guides...",
        )

    def _show_results(self, result: object) -> None:
        if not isinstance(result, list) or not all(
            isinstance(guide, dict)
            and all(
                isinstance(guide.get(key), str)
                for key in ("guide_id", "title", "version", "status", "snippet")
            )
            for guide in result
        ):
            self.status.setText(
                "Server error: The API returned an invalid guide search response."
            )
            return

        for guide in result:
            item = QListWidgetItem(
                f"{guide['title']} ({guide['guide_id']}) · v{guide['version']}"
            )
            item.setData(Qt.ItemDataRole.UserRole, guide["guide_id"])
            item.setToolTip(guide["snippet"])
            self.results.addItem(item)

        self.status.setText(
            "Select a guide to read it." if result else "No guides found."
        )

    def _select_result(
        self, current: QListWidgetItem | None, previous: QListWidgetItem | None
    ) -> None:
        if current is None or current is previous:
            return
        guide_id = current.data(Qt.ItemDataRole.UserRole)
        if isinstance(guide_id, str):
            self.open_guide(guide_id)

    def open_guide(self, guide_id: str) -> None:
        guide_id = guide_id.strip()
        if not guide_id:
            return
        self._start_task(
            lambda: self.api_client.get_guide(guide_id),
            self._show_guide,
            f"Loading {guide_id}...",
        )

    def _show_guide(self, result: object) -> None:
        required = ("guide_id", "title", "version", "status", "content_md")
        if not isinstance(result, dict) or not all(
            isinstance(result.get(key), str) for key in required
        ):
            self.status.setText("Server error: The API returned an invalid guide response.")
            return

        self.guide_heading.setText(
            f"{result['title']} ({result['guide_id']}) · "
            f"v{result['version']} · {result['status']}"
        )
        self.content.setMarkdown(result["content_md"])
        self._highlight_guide_links()
        self.status.setText(f"Opened {result['guide_id']}.")

    def _highlight_guide_links(self) -> None:
        document = self.content.document()
        block = document.begin()
        while block.isValid():
            fragments = block.begin()
            while not fragments.atEnd():
                fragment = fragments.fragment()
                if fragment.isValid() and fragment.charFormat().isAnchor():
                    cursor = QTextCursor(document)
                    cursor.setPosition(fragment.position())
                    cursor.setPosition(
                        fragment.position() + fragment.length(),
                        QTextCursor.MoveMode.KeepAnchor,
                    )
                    char_format = fragment.charFormat()
                    char_format.setForeground(QColor("#005ea8"))
                    char_format.setFontWeight(QFont.Weight.Bold)
                    char_format.setFontUnderline(True)
                    cursor.setCharFormat(char_format)
                fragments += 1
            block = block.next()

    def _open_link(self, url: QUrl) -> None:
        if url.scheme().casefold() != "guide":
            return
        guide_id = (url.path() or url.host()).strip("/")
        if guide_id:
            self.open_guide(guide_id)
