from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING
from urllib.parse import quote

from playwright.sync_api import expect
from python_sbb_polarion.types import MediaType

from tests.export_form_ui_test_case import CONVERT_JOBS_PATH, EXPORT_BUTTON_OF_DIALOG, EXPORT_TIMEOUT_MS, IDS_OF_DIALOG, MERGE_NOT_OFFERED, PAGE_BEHIND_COVERED, ROWS_OF_SOME_KINDS, ExportFormUiTestCase


if TYPE_CHECKING:
    from collections.abc import Callable

    from playwright.sync_api import Download, Locator, Page, Request, Route
    from python_sbb_polarion.types import JsonDict


# The page of the project template with a bulk export widget for each kind of item which has no collection
BULK_EXPORT_PAGE: str = "Testing/Bulk PDF Export of Items"
# The widgets of that page. The one of the documents lists the ones its query selects, sorted by title
WIDGET_OF_DOCUMENTS: str = "#polarion_client1"
WIDGET_OF_REPORTS: str = "#polarion_client2"
WIDGET_OF_TEST_RUNS: str = "#polarion_client3"
DOCUMENTS_OF_WIDGET: list[str] = ["Collection Module A", "Collection Module B", "Collection Module C"]
SPACE_OF_DOCUMENTS: str = "Testing"
DOCUMENT_A: str = "Collection Module A"
DOCUMENT_B: str = "Collection Module B"
REPORT: str = "Epic Statistics"
SPACE_OF_REPORT: str = "Specification"
TEST_RUN: str = "1_0 FMST"
# A widget is the same markup in each of its places on the page, ids included
EXPORT_BUTTON_OF_WIDGET: str = "#bulk-export-pdf"
ROW: str = "input.export-item"
ALL_ROWS: str = "#export-all"
AUTO_SELECT: str = f"#{IDS_OF_DIALOG}auto-select-style-package"
STYLE_PACKAGE_SELECT: str = f"#{IDS_OF_DIALOG}style-package-select"
FILE_NAME: str = f"#{IDS_OF_DIALOG}filename"
# The dialog which follows the export of the selection, a row for each item
PROGRESS: str = "#bulk-pdf-export-popup"
ROW_OF_PROGRESS: str = f"{PROGRESS} .export-item"
# What a row says of its item. A row holds what the server warned of too, which is not the same on every server
ITEM_OF_PROGRESS: str = f"{ROW_OF_PROGRESS} .title"
RESULT_OF_PROGRESS: str = f"{PROGRESS} .result"
FINISHED: str = "Export successfully finished"
FINISHED_WITH_ERRORS: str = "Export finished with errors"
CLOSE_BUTTON: str = "Close"
# It keeps its settings to itself, and the selection is exported with them where it is picked
PACKAGE: str = "UI bulk export"
SETTINGS_OF_PACKAGE: JsonDict = {
    "exposeSettings": False,
    "paperSize": "A3",
}
# It shows its settings in the form, so the rows the dialog offers a selection can be told
SHOWING_PACKAGE: str = "UI bulk export settings"
SETTINGS_OF_SHOWING_PACKAGE: JsonDict = {
    "exposeSettings": True,
}
ANOTHER_TEST_RUN: str = "1_0 UAT"
ANOTHER_REPORT: str = "Requirement Statistics"
ATTACHMENTS_FILTER: str = "*.pdf"
FAILURE: str = "The server could not export this one"
LOOK_OF_PROGRESS: str = "test_bulk_export_ui_progress_finished"
LOOK_OF_WIDGET: str = "test_bulk_export_ui_widget_of_documents"
LOOK_OF_DIALOG: str = "test_bulk_export_ui_dialog_of_documents"
# Around the round corners of a dialog, and through its edges where it starts between two pixels, the page shows
# A row also holds what the server warned of, such as a picture of the header it did not reach, which is
# not the same on every server, so the warnings are left out of the picture
LOOK_ALONE: str = "dialog::backdrop { background: rgb(255, 255, 255) !important; } .warning-message { display: none !important; }"
DOWNLOAD_POLL_INTERVAL_MS: int = 500


def is_convert_request(request: Request) -> bool:
    return request.method == "POST" and request.url.endswith(CONVERT_JOBS_PATH)


class PdfExporterBulkExportUiTest(ExportFormUiTestCase):
    """The bulk export widget of a live report exports the rows ticked in it, each as an item of its kind.

    The widget lists documents, reports or test runs. Its button opens the export dialog for the selection,
    which has no file name to offer and, over documents, picks a style package for each of them unless told
    which one to use. The export of the selection is then run by the browser, an item after another, and a
    dialog shows how each of them ended.

    A test of the REST API exports an item at a time and knows nothing of a selection: of a row which was
    ticked and not exported, of a request which names a document as a report, or of a failure of one item
    which stops the others or is not shown.

    The browser logs in as a user, which a run with a token alone cannot do, so these tests are skipped
    where no user is given.
    """

    def test_widget_lists_what_its_query_selects_and_exports_only_once_a_row_is_ticked(self) -> None:
        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_DOCUMENTS)
            rows: Locator = widget.locator(ROW)
            export_button: Locator = widget.locator(EXPORT_BUTTON_OF_WIDGET)

            expect(rows).to_have_count(len(DOCUMENTS_OF_WIDGET))
            # In the order the widget is told to sort them in
            listed: list[str] = [str(rows.nth(index).get_attribute("data-id")) for index in range(len(DOCUMENTS_OF_WIDGET))]
            self.assertEqual(DOCUMENTS_OF_WIDGET, listed)

            expect(export_button).to_have_attribute("aria-disabled", "true")
            self._row(widget, DOCUMENT_A).check()
            expect(export_button).to_have_attribute("aria-disabled", "false")
            # A row ticked among the others, and the button it enables
            self._assert_looks_as_expected(widget, LOOK_OF_WIDGET)
            self._row(widget, DOCUMENT_A).uncheck()
            expect(export_button).to_have_attribute("aria-disabled", "true")

            # The checkbox of the header ticks every row, and takes the ticks back
            widget.locator(ALL_ROWS).check()
            index: int
            for index in range(len(DOCUMENTS_OF_WIDGET)):
                expect(rows.nth(index)).to_be_checked()
            expect(export_button).to_have_attribute("aria-disabled", "false")
            widget.locator(ALL_ROWS).uncheck()
            for index in range(len(DOCUMENTS_OF_WIDGET)):
                expect(rows.nth(index)).not_to_be_checked()

            # A widget counts its own rows alone: a tick in another one does not enable this button
            self._row(page.locator(WIDGET_OF_TEST_RUNS), TEST_RUN).check()
            expect(export_button).to_have_attribute("aria-disabled", "true")
        finally:
            page.close()

    def test_ticked_documents_are_exported_each_with_the_style_package_picked_for_it(self) -> None:
        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_DOCUMENTS)
            self._row(widget, DOCUMENT_A).check()
            self._row(widget, DOCUMENT_B).check()
            ticked: list[str] = self._ticked(widget)
            dialog: Locator = self._open_dialog_of_widget(page, widget)

            # The server picks a package for each document, so the dialog has none to show, and no name for many files
            expect(dialog.locator(AUTO_SELECT)).to_be_checked()
            expect(dialog.locator(STYLE_PACKAGE_SELECT)).to_have_count(0)
            expect(dialog.locator(FILE_NAME)).to_have_count(0)
            self._assert_looks_as_expected(dialog, LOOK_OF_DIALOG, style=PAGE_BEHIND_COVERED + MERGE_NOT_OFFERED)

            exports: list[JsonDict]
            downloads: list[Download]
            exports, downloads = self._export_selection(page, 2)

            expect(page.locator(RESULT_OF_PROGRESS)).to_have_text(FINISHED)
            # The items are exported, and shown, in the order the widget lists them in
            expect(page.locator(ITEM_OF_PROGRESS)).to_have_text([f"Document: {SPACE_OF_DOCUMENTS} / {document}" for document in ticked])
            page.locator(PROGRESS).screenshot(path=self.output_image(LOOK_OF_PROGRESS), animations="disabled", caret="hide", style=LOOK_ALONE)
            self.assert_image_matches_expected(LOOK_OF_PROGRESS)

            # The button of the footer: the cross of the header is named the same
            page.get_by_role("dialog").get_by_text(CLOSE_BUTTON, exact=True).click()
            expect(page.locator(PROGRESS)).to_have_count(0)
        finally:
            page.close()

        self.assertEqual({DOCUMENT_A, DOCUMENT_B}, set(ticked))
        self.assertEqual([f"{SPACE_OF_DOCUMENTS}/{document}" for document in ticked], [export.get("locationPath") for export in exports])
        export: JsonDict
        for export in exports:
            self.assertEqual("LIVE_DOC", export.get("documentType"))
            self.assertEqual(self.project_id, export.get("projectId"))
            self.assertIs(True, export.get("autoSelectStylePackage"))
            self.assertNotIn("fileName", export)
        # Each file is named by the server after its own document
        names: list[str] = sorted(download.suggested_filename for download in downloads)
        self.assertEqual(2, len(names), names)
        self.assertIn(DOCUMENT_A, names[0])
        self.assertIn(DOCUMENT_B, names[1])

    def test_ticked_documents_are_exported_with_the_style_package_the_user_picks(self) -> None:
        self._create_style_package(PACKAGE, SETTINGS_OF_PACKAGE)

        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_DOCUMENTS)
            self._row(widget, DOCUMENT_A).check()
            self._row(widget, DOCUMENT_B).check()
            dialog: Locator = self._open_dialog_of_widget(page, widget)

            # The dropdown of the packages is in the dialog only while the server is not left to pick
            dialog.locator(AUTO_SELECT).uncheck()
            expect(dialog.locator(STYLE_PACKAGE_SELECT)).to_have_count(1)
            self._pick_style_package(page, IDS_OF_DIALOG, PACKAGE)

            exports: list[JsonDict]
            exports, _ = self._export_selection(page, 2)
            expect(page.locator(RESULT_OF_PROGRESS)).to_have_text(FINISHED)
        finally:
            page.close()

        self.assertEqual(2, len(exports))
        export: JsonDict
        for export in exports:
            self.assertIs(False, export.get("autoSelectStylePackage"))
            self.assertEqual("A3", export.get("paperSize"))

    def test_ticked_report_is_exported_as_a_report(self) -> None:
        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_REPORTS)
            self._row(widget, REPORT).check()
            dialog: Locator = self._open_dialog_of_widget(page, widget)

            # A package is picked by the server for documents alone, so a report is given the dropdown at once
            expect(dialog.locator(AUTO_SELECT)).to_have_count(0)
            expect(dialog.locator(STYLE_PACKAGE_SELECT)).to_have_count(1)
            expect(dialog.locator(FILE_NAME)).to_have_count(0)

            exports: list[JsonDict]
            downloads: list[Download]
            exports, downloads = self._export_selection(page, 1)
            expect(page.locator(RESULT_OF_PROGRESS)).to_have_text(FINISHED)
            expect(page.locator(ITEM_OF_PROGRESS)).to_have_text([f"Report: {SPACE_OF_REPORT} / {REPORT}"])
        finally:
            page.close()

        self.assertEqual(1, len(exports))
        self.assertEqual("LIVE_REPORT", exports[0].get("documentType"))
        self.assertEqual(f"{SPACE_OF_REPORT}/{REPORT}", exports[0].get("locationPath"))
        self.assertNotIn("autoSelectStylePackage", exports[0])
        self.assertIn(REPORT, downloads[0].suggested_filename)

    def test_ticked_test_run_is_exported_as_a_test_run(self) -> None:
        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_TEST_RUNS)
            self._row(widget, TEST_RUN).check()
            self._open_dialog_of_widget(page, widget)

            exports: list[JsonDict]
            exports, _ = self._export_selection(page, 1)
            expect(page.locator(RESULT_OF_PROGRESS)).to_have_text(FINISHED)
            expect(page.locator(ITEM_OF_PROGRESS)).to_have_text([f"Test Run: {TEST_RUN}"])
        finally:
            page.close()

        self.assertEqual(1, len(exports))
        self.assertEqual("TEST_RUN", exports[0].get("documentType"))
        # A test run has no place in a space: it is named by its id, as the address of its page names it
        self.assertNotIn("locationPath", exports[0])
        self.assertEqual({"id": TEST_RUN}, exports[0].get("urlQueryParameters"))

    def test_dialog_of_ticked_documents_offers_what_a_document_has(self) -> None:
        self._create_style_package(SHOWING_PACKAGE, SETTINGS_OF_SHOWING_PACKAGE)

        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_DOCUMENTS)
            self._row(widget, DOCUMENT_A).check()
            self._row(widget, DOCUMENT_B).check()
            dialog: Locator = self._open_dialog_of_widget(page, widget)
            dialog.locator(AUTO_SELECT).uncheck()
            self._pick_style_package(page, IDS_OF_DIALOG, SHOWING_PACKAGE)

            self.assertEqual(set(ROWS_OF_SOME_KINDS) - {"download-attachments"}, self._rows_offered(dialog, IDS_OF_DIALOG))
        finally:
            page.close()

    def test_dialog_of_ticked_reports_offers_what_a_page_has_and_exports_each_as_a_report(self) -> None:
        self._create_style_package(SHOWING_PACKAGE, SETTINGS_OF_SHOWING_PACKAGE)

        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_REPORTS)
            self._row(widget, REPORT).check()
            self._row(widget, ANOTHER_REPORT).check()
            ticked: list[str] = self._ticked(widget)
            dialog: Locator = self._open_dialog_of_widget(page, widget)
            self._pick_style_package(page, IDS_OF_DIALOG, SHOWING_PACKAGE)

            self.assertEqual(set(), self._rows_offered(dialog, IDS_OF_DIALOG))

            exports: list[JsonDict]
            downloads: list[Download]
            exports, downloads = self._export_selection(page, 2)
            expect(page.locator(RESULT_OF_PROGRESS)).to_have_text(FINISHED)
            expect(page.locator(ITEM_OF_PROGRESS)).to_have_text([f"Report: {SPACE_OF_REPORT} / {report}" for report in ticked])
        finally:
            page.close()

        self.assertEqual({REPORT, ANOTHER_REPORT}, set(ticked))
        self.assertEqual([f"{SPACE_OF_REPORT}/{report}" for report in ticked], [export.get("locationPath") for export in exports])
        self.assertEqual({"LIVE_REPORT"}, {export.get("documentType") for export in exports})
        self.assertEqual(2, len(downloads))

    def test_dialog_of_ticked_test_runs_offers_what_a_test_run_has_and_exports_each_with_its_attachments(self) -> None:
        self._create_style_package(SHOWING_PACKAGE, SETTINGS_OF_SHOWING_PACKAGE)

        page: Page = self._open_report()
        try:
            widget: Locator = page.locator(WIDGET_OF_TEST_RUNS)
            self._row(widget, TEST_RUN).check()
            self._row(widget, ANOTHER_TEST_RUN).check()
            ticked: list[str] = self._ticked(widget)
            dialog: Locator = self._open_dialog_of_widget(page, widget)
            self._pick_style_package(page, IDS_OF_DIALOG, SHOWING_PACKAGE)

            self.assertEqual({"fit-to-page", "download-attachments"}, self._rows_offered(dialog, IDS_OF_DIALOG))

            # Embedded, so each test run is one file: left beside it, the attachments are saved each on its own
            dialog.locator(f"#{IDS_OF_DIALOG}download-attachments").check()
            dialog.locator(f"#{IDS_OF_DIALOG}embed-attachments").check()
            dialog.locator(f"#{IDS_OF_DIALOG}attachments-filter").fill(ATTACHMENTS_FILTER)

            exports: list[JsonDict]
            downloads: list[Download]
            exports, downloads = self._export_selection(page, 2)
            expect(page.locator(RESULT_OF_PROGRESS)).to_have_text(FINISHED)
            expect(page.locator(ITEM_OF_PROGRESS)).to_have_text([f"Test Run: {test_run}" for test_run in ticked])
        finally:
            page.close()

        self.assertEqual({TEST_RUN, ANOTHER_TEST_RUN}, set(ticked))
        # Each request names its own test run, and carries what the dialog said of the attachments
        self.assertEqual([{"id": test_run} for test_run in ticked], [export.get("urlQueryParameters") for export in exports])
        export: JsonDict
        for export in exports:
            self.assertEqual("TEST_RUN", export.get("documentType"))
            self.assertEqual(ATTACHMENTS_FILTER, export.get("attachmentsFilter"))
            self.assertIs(True, export.get("embedAttachments"))
        self.assertEqual(2, len(downloads))

    def test_failure_of_one_document_is_shown_on_its_row_and_does_not_stop_the_others(self) -> None:
        page: Page = self._open_report()
        try:

            def fail_document_a(route: Route) -> None:
                if DOCUMENT_A in (route.request.post_data or ""):
                    route.fulfill(status=HTTPStatus.INTERNAL_SERVER_ERROR, content_type=MediaType.JSON, body=json.dumps({"message": FAILURE}))
                else:
                    route.continue_()

            # The answer is given here: a server made to fail for real would fail for a reason of its own
            page.route(f"**{CONVERT_JOBS_PATH}", fail_document_a)

            widget: Locator = page.locator(WIDGET_OF_DOCUMENTS)
            self._row(widget, DOCUMENT_A).check()
            self._row(widget, DOCUMENT_B).check()
            self._open_dialog_of_widget(page, widget)

            downloads: list[Download]
            _, downloads = self._export_selection(page, 1)

            expect(page.locator(RESULT_OF_PROGRESS)).to_have_text(FINISHED_WITH_ERRORS)
            failed: Locator = page.locator(ROW_OF_PROGRESS, has_text=DOCUMENT_A)
            expect(failed).to_contain_text(FAILURE)
            expect(failed).to_contain_class("error")
            expect(page.locator(ROW_OF_PROGRESS, has_text=DOCUMENT_B)).to_contain_class("finished")
        finally:
            page.close()

        self.assertEqual(1, len(downloads))
        self.assertIn(DOCUMENT_B, downloads[0].suggested_filename)

    def _open_report(self) -> Page:
        space: str
        name: str
        space, name = BULK_EXPORT_PAGE.split("/")
        page: Page = self._open_page(f"/polarion/#/project/{quote(self.project_id)}/wiki/{quote(space)}/{quote(name)}")
        # The rows of the last widget are read last
        page.locator(WIDGET_OF_TEST_RUNS).locator(ROW).first.wait_for()
        return page

    @staticmethod
    def _row(widget: Locator, item: str) -> Locator:
        return widget.locator(f"{ROW}[data-id='{item}']")

    @staticmethod
    def _ticked(widget: Locator) -> list[str]:
        """The items ticked in the widget, in the order it lists them in."""
        return widget.locator(f"{ROW}:checked").evaluate_all("rows => rows.map(row => row.dataset.id)")

    @staticmethod
    def _open_dialog_of_widget(page: Page, widget: Locator) -> Locator:
        """Open the export dialog for the rows ticked in the widget, and return it once it has read what it shows."""
        widget.locator(EXPORT_BUTTON_OF_WIDGET).click()
        expect(page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True)).to_be_enabled()
        return page.get_by_role("dialog")

    @staticmethod
    def _export_selection(page: Page, expected_downloads: int) -> tuple[list[JsonDict], list[Download]]:
        """Export the selection the dialog is open for, and return what was asked for each item and the files saved.

        Args:
            page: The page of the report, with the export dialog of a widget open
            expected_downloads: How many files the export saves, which are waited for
        """
        requests: list[Request] = []
        downloads: list[Download] = []
        page.on("request", lambda request: requests.append(request) if is_convert_request(request) else None)
        # Not the method of the list itself: Playwright marks a handler, and a method of a built-in cannot be marked
        page.on("download", lambda download: downloads.append(download))  # noqa: PLW0108

        click_export: Callable[[], None] = page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True).click
        click_export()
        # The run is over when the dialog says how it ended, and a file may reach the browser a moment later
        page.locator(RESULT_OF_PROGRESS).wait_for(timeout=EXPORT_TIMEOUT_MS)
        waited_ms: int = 0
        while len(downloads) < expected_downloads and waited_ms < EXPORT_TIMEOUT_MS:
            page.wait_for_timeout(DOWNLOAD_POLL_INTERVAL_MS)
            waited_ms += DOWNLOAD_POLL_INTERVAL_MS
        return [json.loads(request.post_data or "{}") for request in requests], downloads
