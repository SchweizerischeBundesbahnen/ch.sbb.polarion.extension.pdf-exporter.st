from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import quote

from playwright.sync_api import expect

from tests.export_form_ui_test_case import IDS_OF_DIALOG, PAGE_BEHIND_COVERED, ROWS_OF_SOME_KINDS, ExportFormUiTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page
    from python_sbb_polarion.types import JsonDict

    from tests.export_form_ui_test_case import Export


DOCUMENT: str = "Testing/Collection Module A"
LIVE_REPORT: str = "Specification/Epic Statistics"
WIKI_PAGE: str = "Specification/Test Wiki page"
TEST_RUN: str = "1_0 FMST"
# The name of a test run ends with its title
FILE_NAME_OF_TEST_RUN: re.Pattern[str] = re.compile(r"^E-Library 1_0 FMST.*\.pdf$")
# It shows its settings in the form, so the rows the form offers an item can be told
PACKAGE: str = "UI settings of every kind"
SETTINGS_OF_PACKAGE: JsonDict = {
    "exposeSettings": True,
}
# What only a document has: chapters, work items with their links and attributes, comments, enums, fields
ROWS_OF_DOCUMENT: set[str] = set(ROWS_OF_SOME_KINDS) - {"download-attachments"}
# A test run is a page with attachments, whose tables may be wider than the paper
ROWS_OF_TEST_RUN: set[str] = {"fit-to-page", "download-attachments"}
# A report and a wiki page are pages and nothing else
ROWS_OF_PAGE: set[str] = set()
# The rows of the attachments, which are in the form only while attachments are asked for
OPTIONS_OF_ATTACHMENTS: tuple[str, ...] = ("embed-attachments", "attachments-filter", "testcase-field-id")
ATTACHMENTS_FILTER: str = "*.pdf"
LOOK_OF_DOCUMENT: str = "test_export_form_by_kind_ui_dialog_of_document"
LOOK_OF_LIVE_REPORT: str = "test_export_form_by_kind_ui_dialog_of_live_report"
LOOK_OF_WIKI_PAGE: str = "test_export_form_by_kind_ui_dialog_of_wiki_page"
LOOK_OF_TEST_RUN: str = "test_export_form_by_kind_ui_dialog_of_test_run"
LOOK_OF_TEST_RUN_WITH_ATTACHMENTS: str = "test_export_form_by_kind_ui_dialog_of_test_run_with_attachments"


class PdfExporterExportFormByKindUiTest(ExportFormUiTestCase):
    """The export dialog offers an item the settings its kind has, and exports it as an item of that kind.

    One dialog exports documents, live reports, wiki pages and test runs. It is told the kind by the button
    which opens it and by the address of the page, and leaves out the rows which mean nothing for that kind:
    a report has no chapters to pick, and only a test run has attachments.

    A test of the REST API names the kind itself, so it tells nothing of a dialog which takes a test run for
    a report, offers a wiki page the comments of a document, or exports attachments nobody asked for.

    The rows are told by their ids, which says they are there and not how they are laid out, so the dialog
    of each kind is compared with a picture of it as well.
    """

    def setUp(self) -> None:
        super().setUp()
        self._create_style_package(PACKAGE, SETTINGS_OF_PACKAGE)

    def test_dialog_of_a_document_offers_what_a_document_has(self) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            self._show_dialog(page)
            self.assertEqual(ROWS_OF_DOCUMENT, self._rows_of_package(page))
            # A document is named by its project, its space and itself, which are the same on every server
            self._assert_dialog_looks_as_expected(page, LOOK_OF_DOCUMENT, file_name_differs=False)
        finally:
            page.close()

    def test_dialog_of_a_live_report_offers_what_a_page_has(self) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(LIVE_REPORT)))
        try:
            self._show_dialog(page)
            self.assertEqual(ROWS_OF_PAGE, self._rows_of_package(page))
            self._assert_dialog_looks_as_expected(page, LOOK_OF_LIVE_REPORT)
        finally:
            page.close()

    def test_dialog_of_a_wiki_page_offers_what_a_page_has(self) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(WIKI_PAGE)))
        try:
            self._show_dialog_of_wiki_page(page)
            self.assertEqual(ROWS_OF_PAGE, self._rows_of_package(page))
            self._assert_dialog_looks_as_expected(page, LOOK_OF_WIKI_PAGE)
        finally:
            page.close()

    def test_dialog_of_a_test_run_offers_what_a_test_run_has_and_exports_it_as_one(self) -> None:
        page: Page = self.ui_browser.open_page(self._test_run_path())
        try:
            export_button: Locator = self._show_dialog(page)
            form: Locator = self._form(page, IDS_OF_DIALOG)
            self.assertEqual(ROWS_OF_TEST_RUN, self._rows_of_package(page))
            self._assert_dialog_looks_as_expected(page, LOOK_OF_TEST_RUN)

            file_name: Locator = form.locator(f"#{IDS_OF_DIALOG}filename")
            expect(file_name).to_have_value(FILE_NAME_OF_TEST_RUN)
            offered: str = file_name.input_value()

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual("TEST_RUN", export.params.get("documentType"))
        # A test run has no place in a space: it is named by its id, as the address of its page names it
        self.assertEqual({"id": TEST_RUN}, export.params.get("urlQueryParameters"))
        self.assertEqual(offered, export.file_name)
        # Attachments are exported only where they are asked for
        self.assertNotIn("attachmentsFilter", export.params)
        self.assertIs(False, export.params.get("embedAttachments"))

    def test_dialog_of_a_test_run_offers_the_options_of_attachments_while_they_are_asked_for_and_exports_them(self) -> None:
        page: Page = self.ui_browser.open_page(self._test_run_path())
        try:
            export_button: Locator = self._show_dialog(page)
            form: Locator = self._form(page, IDS_OF_DIALOG)
            self._rows_of_package(page)

            option: str
            for option in OPTIONS_OF_ATTACHMENTS:
                expect(form.locator(f"#{IDS_OF_DIALOG}{option}")).to_have_count(0)
            form.locator(f"#{IDS_OF_DIALOG}download-attachments").check()
            for option in OPTIONS_OF_ATTACHMENTS:
                expect(form.locator(f"#{IDS_OF_DIALOG}{option}")).to_be_visible()

            # Embedded, so the export is one file: left beside it, the attachments are saved each on its own
            form.locator(f"#{IDS_OF_DIALOG}embed-attachments").check()
            form.locator(f"#{IDS_OF_DIALOG}attachments-filter").fill(ATTACHMENTS_FILTER)
            self._assert_dialog_looks_as_expected(page, LOOK_OF_TEST_RUN_WITH_ATTACHMENTS)

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual(ATTACHMENTS_FILTER, export.params.get("attachmentsFilter"))
        self.assertIs(True, export.params.get("embedAttachments"))
        # No field of the test cases was named, so the attachments of every one of them are meant
        self.assertNotIn("testcaseFieldId", export.params)

    def test_dialog_of_a_test_run_exports_no_attachments_once_they_are_switched_off(self) -> None:
        page: Page = self.ui_browser.open_page(self._test_run_path())
        try:
            export_button: Locator = self._show_dialog(page)
            form: Locator = self._form(page, IDS_OF_DIALOG)
            self._rows_of_package(page)

            form.locator(f"#{IDS_OF_DIALOG}download-attachments").check()
            form.locator(f"#{IDS_OF_DIALOG}embed-attachments").check()
            form.locator(f"#{IDS_OF_DIALOG}attachments-filter").fill(ATTACHMENTS_FILTER)
            form.locator(f"#{IDS_OF_DIALOG}download-attachments").uncheck()
            option: str
            for option in OPTIONS_OF_ATTACHMENTS:
                expect(form.locator(f"#{IDS_OF_DIALOG}{option}")).to_have_count(0)

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        # What was filled in stays behind the switch, and none of it is exported
        self.assertNotIn("attachmentsFilter", export.params)
        self.assertIs(False, export.params.get("embedAttachments"))

    def _test_run_path(self) -> str:
        return f"/polarion/#/project/{self.project_id}/testrun?id={quote(TEST_RUN)}"

    def _assert_dialog_looks_as_expected(self, page: Page, name: str, file_name_differs: bool = True) -> None:
        """Compare the dialog with the picture of it.

        Args:
            page: The page with the dialog open
            name: The name of the expected picture, without its extension
            file_name_differs: Whether the file name is painted over: the one of a page or a test run ends with a date or a title of the server
        """
        dialog: Locator = self._form(page, IDS_OF_DIALOG)
        self._assert_looks_as_expected(dialog, name, covered=dialog.locator(f"#{IDS_OF_DIALOG}filename") if file_name_differs else None, style=PAGE_BEHIND_COVERED)

    def _rows_of_package(self, page: Page) -> set[str]:
        """Pick the style package which shows its settings, and return the rows the dialog offers with it."""
        self._pick_style_package(page, IDS_OF_DIALOG, PACKAGE)
        return self._rows_offered(self._form(page, IDS_OF_DIALOG), IDS_OF_DIALOG)
