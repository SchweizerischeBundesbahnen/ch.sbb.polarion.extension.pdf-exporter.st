from __future__ import annotations

import json
import os
import unittest
from typing import TYPE_CHECKING
from urllib.parse import quote

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect
from python_sbb_polarion.util import abs_path
from python_sbb_polarion.util.argparse import get_script_arguments

from tests.collection_test_case import pdf_text
from tests.export_form_ui_test_case import MERGE_NOT_OFFERED, PolarionPageTestCase
from tests.modules_collection_test_case import MODULE_A, MODULE_C, PAGES_AT_HEAD, PAGES_IN_COLLECTION, ModulesCollectionTestCase


if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable
    from pathlib import Path

    from playwright.sync_api import Download, Locator, Page, Request
    from python_sbb_polarion.types import JsonDict


EXPORT_BUTTON_OF_TOOLBAR: str = "Export to PDF"
EXPORT_BUTTON_OF_DIALOG: str = "Export"
# The button of the pdf-exporter section of the Document Properties sidebar
EXPORT_BUTTON_OF_PANEL: str = "#export-pdf"
SHOW_SIDEBAR_BUTTON: str = "Show Sidebar"
DOCUMENT_PROPERTIES_MENU_ITEM: str = ".polarion-MenuButton-Label:visible"
DOCUMENT_PROPERTIES: str = "Document Properties"
# How long a sidebar the user has pinned takes to show after the document
PINNED_SIDEBAR_TIMEOUT_MS: int = 10000
# The page of the project template which lists the collections in the bulk export widget
BULK_EXPORT_PAGE: str = "Testing/Bulk PDF Export"
EXPORT_BUTTON_OF_WIDGET: str = "#bulk-export-pdf"
# The "Export to PDF Button" widget of that page, which is the button of the report itself
EXPORT_BUTTON_OF_REPORT: str = "#polarion_client2 a"
# What the button of a report asks where rows are ticked in a bulk export widget of it
CONTINUE_BUTTON_OF_CHOICE: str = "Continue"
THE_REPORT_IN_CHOICE: str = "This report"
THE_SELECTION_IN_CHOICE: str = "1 selected item from"
LIVE_REPORT: str = "LIVE_REPORT"
# What the forms look like, each compared with a picture of it
LOOK_OF_DIALOG: str = "test_collection_ui_export_dialog"
LOOK_OF_PANEL: str = "test_collection_ui_document_properties_panel"
LOOK_OF_CHOICE: str = "test_collection_ui_choice_of_report_button"
LOOK_OF_DIALOG_OF_WIDGET: str = "test_collection_ui_export_dialog_of_widget"
LOOK_OF_DIALOG_OF_REPORT: str = "test_collection_ui_export_dialog_of_report"
PANEL: str = "#pdf-exporter-panel"
CONVERT_JOBS_PATH: str = "/pdf-exporter/rest/internal/convert/jobs"
EXPORT_TIMEOUT_MS: int = 120000
DOWNLOAD_POLL_INTERVAL_MS: int = 1000
# The form exports with the style package of the project, which puts a cover page before the document.
# An export through the REST API has none, so the pages of the form have images of their own.
UI_PAGES_AT_HEAD: str = f"{PAGES_AT_HEAD}_ui"
UI_PAGES_IN_COLLECTION: str = f"{PAGES_IN_COLLECTION}_ui"
UI_PAGE_COUNT: int = 2
# Around the round corners of a dialog, and through its edges where it starts between two pixels, the page
# shows. The toolbar of a report is there only on a server which keeps it expanded, so the page is covered
PAGE_BEHIND_COVERED: str = "dialog::backdrop { background: rgb(255, 255, 255) !important; }"


class PdfExporterCollectionUiTest(PolarionPageTestCase, ModulesCollectionTestCase):  # ty: ignore[invalid-generic-class]
    """The export form exports a document as the page it was opened on shows it, from each place it is shown in.

    The collection is named by the address of the page only, and the form is what reads it there and
    sends it with the export. A test of the REST API names the collection itself, so it cannot tell a
    form which leaves the collection out, and that form exports the latest revision without an error.

    The form is in the "Export to PDF" dialog of the toolbar and in the Document Properties sidebar,
    each of which reads the address on its own. The bulk export widget knows the collection from the
    row which was ticked, and has to send it with every document of that collection.

    The button of a report opens the same dialog for the report. Where rows are ticked in a bulk export
    widget of the report it asks first which of the two is meant, and a selection picked there has to
    be exported as the widget exports it.

    The browser logs in as a user, which a run with a token alone cannot do, so these tests are skipped
    where no user is given.
    """

    expected_folder = abs_path("../test-data/expected")
    output_folder = abs_path("../test-data/output")

    @classmethod
    def setUpClass(cls) -> None:
        arguments: argparse.Namespace = get_script_arguments()
        if not (os.environ.get("APP_USERNAME") or arguments.app_username) or not (os.environ.get("APP_PASSWORD") or arguments.app_password):
            raise unittest.SkipTest("the UI tests need a user to log in with: --app_username and --app_password, or APP_USERNAME and APP_PASSWORD")
        super().setUpClass()

    def setUp(self) -> None:
        super().setUp()
        # The header and footer of the project, which every form exports with: the default ones print the time of the export
        self._save_header_footer_settings(self.HEADER_FOOTER_WITHOUT_TIMESTAMP)

    def test_export_dialog_exports_the_document_as_the_collection_holds_it(self) -> None:
        export_params: JsonDict
        pdf: bytes
        export_params, pdf = self._export(self._path_in_collection(), self._start_export_in_dialog)

        self.assertEqual(self.collection_id, export_params.get("collection"))
        self._compare_pages(pdf, UI_PAGES_IN_COLLECTION)

    def test_export_dialog_exports_the_document_at_head_outside_of_a_collection(self) -> None:
        export_params: JsonDict
        pdf: bytes
        export_params, pdf = self._export(self._path_outside_of_collection(), self._start_export_in_dialog)

        self.assertNotIn("collection", export_params)
        self._compare_pages(pdf, UI_PAGES_AT_HEAD)

    def test_document_properties_panel_exports_the_document_as_the_collection_holds_it(self) -> None:
        export_params: JsonDict
        pdf: bytes
        export_params, pdf = self._export(self._path_in_collection(), self._start_export_in_panel)

        self.assertEqual(self.collection_id, export_params.get("collection"))
        self._compare_pages(pdf, UI_PAGES_IN_COLLECTION)

    def test_document_properties_panel_exports_the_document_at_head_outside_of_a_collection(self) -> None:
        export_params: JsonDict
        pdf: bytes
        export_params, pdf = self._export(self._path_outside_of_collection(), self._start_export_in_panel)

        self.assertNotIn("collection", export_params)
        self._compare_pages(pdf, UI_PAGES_AT_HEAD)

    def test_bulk_export_widget_exports_each_document_as_the_collection_holds_it(self) -> None:
        self._assert_collection_is_exported(self._export_collection_in_widget(self._open_dialog_of_widget))

    def test_report_button_exports_the_ticked_collection_as_the_widget_does(self) -> None:
        self._assert_collection_is_exported(self._export_collection_in_widget(self._open_dialog_of_widget_from_report_button))

    def test_report_button_exports_the_report_when_it_is_picked_over_the_ticked_collection(self) -> None:
        export_params: JsonDict
        pdf: bytes
        export_params, pdf = self._export(self._path_of_report(), self._start_export_of_report_with_collection_ticked)

        self._assert_report_is_exported(export_params, pdf)

    def test_report_button_exports_the_report_where_nothing_is_ticked(self) -> None:
        export_params: JsonDict
        pdf: bytes
        export_params, pdf = self._export(self._path_of_report(), self._start_export_of_report)

        self._assert_report_is_exported(export_params, pdf)

    def _assert_collection_is_exported(self, exports: dict[str, tuple[JsonDict, bytes]]) -> None:
        self.assertEqual({MODULE_A, MODULE_C}, set(exports))
        for location, (export_params, _) in exports.items():
            self.assertEqual(self.collection_id, export_params.get("collection"), location)
        self._compare_pages(exports[MODULE_A][1], UI_PAGES_IN_COLLECTION)

    def _assert_report_is_exported(self, export_params: JsonDict, pdf: bytes) -> None:
        # Not compared as an image: the report lists the collections, and the one of this run is named after it
        self.assertEqual(LIVE_REPORT, export_params.get("documentType"))
        self.assertEqual(BULK_EXPORT_PAGE, export_params.get("locationPath"))
        self.assertNotIn("collection", export_params)
        self.assertIn(BULK_EXPORT_PAGE.rsplit("/", maxsplit=1)[-1], pdf_text(pdf))

    def _path_in_collection(self) -> str:
        space: str
        name: str
        space, name = MODULE_A.split("/")
        return f"/polarion/#/project/{quote(self.project_id)}/collection/{quote(str(self.collection_id))}/wiki/{quote(space)}/{quote(name)}"

    def _path_outside_of_collection(self) -> str:
        space: str
        name: str
        space, name = MODULE_A.split("/")
        return f"/polarion/#/project/{quote(self.project_id)}/wiki/{quote(space)}/{quote(name)}"

    def _path_of_report(self) -> str:
        space: str
        name: str
        space, name = BULK_EXPORT_PAGE.split("/")
        return f"/polarion/#/project/{quote(self.project_id)}/wiki/{quote(space)}/{quote(name)}"

    def _tick_collection(self, page: Page) -> None:
        page.locator(f"input.export-item[data-type='BaselineCollection'][data-id='{self.collection_id}']").check()

    def _open_dialog_of_widget(self, page: Page) -> None:
        self._tick_collection(page)
        page.locator(EXPORT_BUTTON_OF_WIDGET).click()
        self._assert_looks_as_expected(self._dialog(page), LOOK_OF_DIALOG_OF_WIDGET)

    def _open_dialog_of_widget_from_report_button(self, page: Page) -> None:
        self._tick_collection(page)
        page.locator(EXPORT_BUTTON_OF_REPORT).click()
        # The selection is what the choice opens with: it is what says the user may mean it
        self.assertTrue(page.get_by_role("radio", name=THE_SELECTION_IN_CHOICE).is_checked())
        self._assert_looks_as_expected(page.get_by_role("dialog"), LOOK_OF_CHOICE)
        page.get_by_role("button", name=CONTINUE_BUTTON_OF_CHOICE, exact=True).click()
        # The dialog the choice leads to is the one the button of the widget opens
        self._assert_looks_as_expected(self._dialog(page), LOOK_OF_DIALOG_OF_WIDGET)

    def _start_export_of_report_with_collection_ticked(self, page: Page) -> Callable[[], None]:
        self._tick_collection(page)
        page.locator(EXPORT_BUTTON_OF_REPORT).click()
        page.get_by_role("radio", name=THE_REPORT_IN_CHOICE, exact=True).check()
        page.get_by_role("button", name=CONTINUE_BUTTON_OF_CHOICE, exact=True).click()
        self._assert_dialog_of_report_looks_as_expected(page)
        return page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True).click

    def _start_export_of_report(self, page: Page) -> Callable[[], None]:
        page.locator(EXPORT_BUTTON_OF_REPORT).click()
        self._assert_dialog_of_report_looks_as_expected(page)
        return page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True).click

    def _start_export_in_dialog(self, page: Page) -> Callable[[], None]:
        page.get_by_title(EXPORT_BUTTON_OF_TOOLBAR).first.click()
        # The collection does not show in the form, so it looks the same on both pages of the document
        self._assert_looks_as_expected(self._dialog(page), LOOK_OF_DIALOG)
        return page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True).click

    def _start_export_in_panel(self, page: Page) -> Callable[[], None]:
        """Show the Document Properties sidebar, unless the user has it pinned, and return the click on its export button."""
        # The toolbar is there when the document is, and the sidebar is shown from it
        page.get_by_title(EXPORT_BUTTON_OF_TOOLBAR).first.wait_for()
        export_button: Locator = page.locator(EXPORT_BUTTON_OF_PANEL)
        try:
            export_button.wait_for(state="visible", timeout=PINNED_SIDEBAR_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            page.get_by_title(SHOW_SIDEBAR_BUTTON).first.click()
            page.locator(DOCUMENT_PROPERTIES_MENU_ITEM, has_text=DOCUMENT_PROPERTIES).first.click()
        expect(export_button).to_be_enabled()
        self._assert_looks_as_expected(page.locator(PANEL), LOOK_OF_PANEL)
        return export_button.click

    def _export(self, path: str, start_export: Callable[[Page], Callable[[], None]]) -> tuple[JsonDict, bytes]:
        """Open the document, export it, and return what the form asked for and the file the browser saved.

        Args:
            path: The address of the document
            start_export: Brings the form up on the page and returns the click which exports
        """
        page: Page = self._open_page(path)
        try:
            click_export: Callable[[], None] = start_export(page)
            with (
                page.expect_request(is_convert_request) as convert_request,
                page.expect_download(timeout=EXPORT_TIMEOUT_MS) as download,
            ):
                click_export()
            return json.loads(convert_request.value.post_data or "{}"), self._saved(download.value, self._test_name())
        finally:
            page.close()

    def _export_collection_in_widget(self, open_dialog_of_widget: Callable[[Page], None]) -> dict[str, tuple[JsonDict, bytes]]:
        """Export the collection ticked in the bulk export widget, and return what was asked for and saved for each of its documents.

        Args:
            open_dialog_of_widget: Ticks the collection and brings up the export dialog of the widget
        """
        page: Page = self._open_page(self._path_of_report())
        try:
            requests: list[Request] = []
            downloads: list[Download] = []
            page.on("request", lambda request: requests.append(request) if is_convert_request(request) else None)
            # Not the method of the list itself: Playwright marks a handler, and a method of a built-in cannot be marked
            page.on("download", lambda download: downloads.append(download))  # noqa: PLW0108

            open_dialog_of_widget(page)
            page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True).click()

            # The collection holds two documents, and the widget saves a file for each
            waited_ms: int = 0
            while len(downloads) < 2 and waited_ms < EXPORT_TIMEOUT_MS:
                page.wait_for_timeout(DOWNLOAD_POLL_INTERVAL_MS)
                waited_ms += DOWNLOAD_POLL_INTERVAL_MS
            self.assertEqual(2, len(downloads), f"the files the widget saved: {[download.suggested_filename for download in downloads]}")

            # A file is named after its document, and neither name of the two is part of the other
            exports: dict[str, tuple[JsonDict, bytes]] = {}
            for request in requests:
                export_params: JsonDict = json.loads(request.post_data or "{}")
                location: str = str(export_params["locationPath"])
                document_name: str = location.rsplit("/", maxsplit=1)[-1]
                saved: Download = next(download for download in downloads if document_name in download.suggested_filename)
                exports[location] = (export_params, self._saved(saved, f"{self._test_name()}_{document_name}"))
            return exports
        finally:
            page.close()

    def _test_name(self) -> str:
        return self.id().rsplit(".", maxsplit=1)[-1]

    def _saved(self, download: Download, name: str) -> bytes:
        pdf_path: Path = self.output_folder / f"{name}.pdf"
        download.save_as(pdf_path)
        return pdf_path.read_bytes()

    @staticmethod
    def _dialog(page: Page) -> Locator:
        """The export dialog, once it has read what it shows: its button is disabled until then."""
        expect(page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True)).to_be_enabled()
        return page.get_by_role("dialog")

    def _assert_dialog_of_report_looks_as_expected(self, page: Page) -> None:
        dialog: Locator = self._dialog(page)
        # The file is named with the revision of the report, which is a number of the server
        self._assert_looks_as_expected(dialog, LOOK_OF_DIALOG_OF_REPORT, covered=dialog.get_by_role("textbox"))

    def _assert_looks_as_expected(self, form: Locator, name: str, covered: Locator | None = None) -> None:
        """Compare a picture of a form with the stored one. What differs is saved next to the picture taken.

        With UPDATE_SNAPSHOTS=1 the picture taken replaces the stored one instead.

        Args:
            form: What the picture is taken of
            name: The name of the picture
            covered: What is painted over in the picture, as it differs from server to server
        """
        form.screenshot(path=self.output_image(name), animations="disabled", caret="hide", mask=[covered] if covered else None, style=PAGE_BEHIND_COVERED + MERGE_NOT_OFFERED)
        self.assert_image_matches_expected(name)

    def _compare_pages(self, pdf: bytes, custom_prefix: str) -> None:
        """Compare the pages of the saved file with the ones the form is expected to export."""
        page_numbers: int = self._pdf_to_png(pdf_bytes=pdf, custom_prefix=custom_prefix, output_folder=self._get_output_folder())
        self.assertEqual(UI_PAGE_COUNT, page_numbers)
        self._compare_pdf_pages(
            custom_prefix=custom_prefix,
            page_numbers=page_numbers,
            expected_folder=self._get_expected_folder(),
            output_folder=self._get_output_folder(),
        )


def is_convert_request(request: Request) -> bool:
    return request.method == "POST" and request.url.endswith(CONVERT_JOBS_PATH)
