import os
import unittest

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QBoxLayout

from company_brain_client.app import HealthWindow


class WindowLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.window = HealthWindow("https://example.test")
        self.addCleanup(self.window.close)
        self.window.show()
        self.application.processEvents()

    def test_resize_preserves_the_open_guide(self) -> None:
        window = self.window
        window.nav_buttons.button(2).click()
        guides = window.guides_view
        guides.content.setMarkdown("# After-hours support")

        for width, height, navigation, panes in (
            (1024, 650, QBoxLayout.Direction.LeftToRight, Qt.Orientation.Horizontal),
            (640, 480, QBoxLayout.Direction.TopToBottom, Qt.Orientation.Vertical),
            (1024, 650, QBoxLayout.Direction.LeftToRight, Qt.Orientation.Horizontal),
        ):
            with self.subTest(width=width, height=height):
                window.resize(width, height)
                self.application.processEvents()
                self.assertEqual((window.width(), window.height()), (width, height))
                self.assertEqual(window.window_layout.direction(), navigation)
                self.assertEqual(guides.splitter.orientation(), panes)
                self.assertIs(window.pages.currentWidget(), guides)
                self.assertEqual(guides.content.toPlainText(), "After-hours support")
                self.assertTrue(window.check_button.isVisible())
                if panes == Qt.Orientation.Vertical:
                    self.assertGreaterEqual(guides.content.viewport().height(), 90)

    def test_maximize_shortcut_keeps_standard_window_controls(self) -> None:
        window = self.window
        controls = (
            Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.assertEqual(window.windowFlags() & controls, controls)

        window.maximize_shortcut.activated.emit()
        self.application.processEvents()
        self.assertTrue(window.isMaximized())
        self.assertFalse(window.isFullScreen())

        window.maximize_shortcut.activated.emit()
        self.application.processEvents()
        self.assertFalse(window.isMaximized())
