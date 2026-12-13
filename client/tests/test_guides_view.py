import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import QApplication, QListWidgetItem

from company_brain_client.guides_view import GuidesView


class GuidesViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.view = GuidesView("https://example.test")

    def tearDown(self) -> None:
        self.view.close()

    def test_markdown_fixture_renders_both_list_styles(self) -> None:
        fixture_path = Path(__file__).parent / "fixtures" / "guide_with_list.md"
        self.view.content.setMarkdown(fixture_path.read_text(encoding="utf-8"))

        rendered = self.view.content.toHtml().lower()

        self.assertIn("<ol ", rendered)
        self.assertIn("<ul ", rendered)
        self.assertIn("customer and device ids", self.view.content.toPlainText().lower())

    def test_internal_guide_links_are_highlighted(self) -> None:
        self.view._show_guide(
            {
                "guide_id": "GUIDE-101",
                "title": "Loan device policy",
                "version": "2.0",
                "status": "published",
                "content_md": "[After-hours procedure](guide:GUIDE-103)",
            }
        )

        link = self.view.content.document().find("After-hours procedure")
        self.assertFalse(link.isNull())
        self.assertTrue(link.charFormat().font().bold())
        self.assertTrue(link.charFormat().fontUnderline())
        self.assertEqual(link.charFormat().foreground().color().name(), "#005ea8")

    def test_keyword_search_finds_and_opens_after_hours_guide(self) -> None:
        search_result = {
            "guide_id": "GUIDE-103",
            "title": "After-hours support",
            "version": "1.0",
            "status": "published",
            "snippet": "Use the internal duty queue.",
        }
        guide = {
            **search_result,
            "content_md": "# After-hours support\n\nUse the internal duty queue.",
        }
        self.view.api_client.search_guides = Mock(return_value=[search_result])
        self.view.api_client.get_guide = Mock(return_value=guide)
        pool = Mock()
        pool.start.side_effect = lambda task: task.run()
        with patch(
            "company_brain_client.guides_view.QThreadPool.globalInstance",
            return_value=pool,
        ):
            self.view.search_input.setText("After hours")
            self.view.search()
            self.assertIn("GUIDE-103", self.view.results.item(0).text())
            self.view.results.setCurrentItem(self.view.results.item(0))

        self.view.api_client.search_guides.assert_called_once_with("After hours")
        self.view.api_client.get_guide.assert_called_once_with("GUIDE-103")
        self.assertIn("After-hours support", self.view.content.toPlainText())

    def test_selecting_and_following_internal_guide_link_opens_linked_guide(self) -> None:
        source_guide = {
            "guide_id": "GUIDE-101",
            "title": "Loan device policy",
            "version": "2.0",
            "status": "published",
            "content_md": (
                "# Loan device policy\n\n"
                "Follow the [after-hours procedure](guide:GUIDE-103)."
            ),
        }
        linked_guide = {
            "guide_id": "GUIDE-103",
            "title": "After-hours support",
            "version": "1.0",
            "status": "published",
            "content_md": "# After-hours support\n\nUse the internal duty queue.",
        }
        self.view.api_client.get_guide = Mock(
            side_effect=(source_guide, linked_guide)
        )
        pool = Mock()
        pool.start.side_effect = lambda task: task.run()
        with patch(
            "company_brain_client.guides_view.QThreadPool.globalInstance",
            return_value=pool,
        ):
            item = QListWidgetItem("Loan device policy (GUIDE-101) · v2.0")
            item.setData(Qt.ItemDataRole.UserRole, "GUIDE-101")
            self.view.results.addItem(item)
            self.view.results.setCurrentItem(item)
            self.assertEqual(
                self.view.guide_heading.text(),
                "Loan device policy (GUIDE-101) · v2.0 · published",
            )
            self.assertIn("Follow the after-hours procedure.", self.view.content.toPlainText())

            self.view.content.anchorClicked.emit(QUrl("guide:GUIDE-103"))

        self.assertEqual(
            [call.args[0] for call in self.view.api_client.get_guide.call_args_list],
            ["GUIDE-101", "GUIDE-103"],
        )
        self.assertEqual(
            self.view.guide_heading.text(),
            "After-hours support (GUIDE-103) · v1.0 · published",
        )
        self.assertIn("internal duty queue", self.view.content.toPlainText())
