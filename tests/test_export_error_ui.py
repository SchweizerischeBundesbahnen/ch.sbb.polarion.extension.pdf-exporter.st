from __future__ import annotations

import unittest
from typing import TYPE_CHECKING
from urllib.parse import quote

from playwright.sync_api import expect

from tests.export_form_ui_test_case import IDS_OF_DIALOG, PANEL, TOAST, ExportFormUiTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page
    from python_sbb_polarion.types import JsonDict


DOCUMENT: str = "Testing/Collection Module A"
REASON: str = "the conversion was made to fail"
FAILURE: str = f"Error occurred during PDF generation: {REASON}"
WRONG_CHAPTERS: str = "Please, provide comma separated list of integer values in 'Specific higher level chapters' field"
# The chapters are a setting of a style package, so the form offers them where the package shows its settings
PACKAGE: str = "UI chapters"
SETTINGS_OF_PACKAGE: JsonDict = {
    "exposeSettings": True,
}
CLOSE_BUTTON: str = "Close"


class PdfExporterExportErrorUiTest(ExportFormUiTestCase):
    """The export form reports an export which failed once, and where the user is looking.

    The dialog and the Document Properties sidebar are both on the page of a document, each with a place
    of its own to report in, and a report is broadcast to both. So it is the form the export was started
    from which has to show it: in the dialog and not in the sidebar under it, and not in the dialog again
    after the sidebar has shown it.

    The answer of the server is given by the test: what is tested is the form, which reports whatever
    the server says.
    """

    def test_dialog_reports_a_failed_export_in_the_dialog_and_nowhere_else(self) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            # Both are on the page, as they are whenever the user has the sidebar shown
            self._show_panel(page)
            export_button: Locator = self._show_dialog(page)
            self._fail_exports(page, REASON)

            export_button.click()

            expect(page.get_by_role("dialog").locator(TOAST)).to_have_text(FAILURE)
            expect(page.locator(TOAST)).to_have_count(1)
            # The form is left usable: the user reads the reason and tries again
            expect(export_button).to_be_enabled()
        finally:
            page.close()

    def test_document_properties_panel_reports_a_failed_export_in_the_panel(self) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show_panel(page)
            self._fail_exports(page, REASON)

            export_button.click()

            expect(page.locator(PANEL).locator(TOAST)).to_have_text(FAILURE)
            expect(page.locator(TOAST)).to_have_count(1)
            expect(export_button).to_be_enabled()
        finally:
            page.close()

    # The dialog of the pdf-exporter does show it again: the place which reports last is the one which was
    # mounted last, and it is handed every report still on the page. The docx-exporter ranks the places and
    # empties the reports when another takes over. This test passes once the pdf-exporter does the same,
    # and the mark is taken off then
    @unittest.expectedFailure
    def test_failure_the_panel_reported_is_not_reported_again_in_the_dialog_opened_over_it(self) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            self._fail_exports(page, REASON)
            self._show_panel(page).click()
            expect(page.locator(PANEL).locator(TOAST)).to_have_count(1)

            self._show_dialog(page)

            expect(page.locator(TOAST)).to_have_count(0)
        finally:
            page.close()

    def test_failure_the_dialog_reported_does_not_move_to_the_panel_when_the_dialog_is_closed(self) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            self._show_panel(page)
            export_button: Locator = self._show_dialog(page)
            self._fail_exports(page, REASON)
            export_button.click()
            dialog: Locator = page.get_by_role("dialog")
            expect(dialog.locator(TOAST)).to_have_count(1)

            dialog.get_by_role("button", name=CLOSE_BUTTON, exact=True).last.click()

            expect(dialog).to_have_count(0)
            expect(page.locator(TOAST)).to_have_count(0)
        finally:
            page.close()

    def test_dialog_refuses_chapters_which_are_not_numbers_and_sends_nothing(self) -> None:
        self._create_style_package(PACKAGE, SETTINGS_OF_PACKAGE)
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show_dialog(page)
            self._pick_style_package(page, IDS_OF_DIALOG, PACKAGE)
            dialog: Locator = page.get_by_role("dialog")
            # Any export the form starts all the same is counted here, and answered so that nothing is saved
            requests: list[str] = self._fail_exports(page, REASON)
            dialog.locator("#popup-specific-chapters").check()
            chapters: Locator = dialog.locator("#popup-chapters")
            chapters.fill("first, second")

            export_button.click()

            # Where it is reported is what the other tests are for: the sidebar may still be reading its form here
            expect(page.locator(TOAST)).to_have_text(WRONG_CHAPTERS)
            # The field which is wrong is the one marked
            expect(chapters).to_have_class("error")
            self.assertEqual([], requests)
        finally:
            page.close()
