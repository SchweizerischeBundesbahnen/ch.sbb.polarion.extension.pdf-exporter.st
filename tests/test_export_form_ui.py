from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

from playwright.sync_api import expect

from tests.export_form_ui_test_case import IDS_OF_DIALOG, IDS_OF_PANEL, ExportFormUiTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page
    from python_sbb_polarion.types import JsonDict

    from tests.export_form_ui_test_case import Export


DOCUMENT: str = "Testing/Collection Module A"
# It shows its settings in the form, and they are not the ones a new style package has
SHOWN_PACKAGE: str = "UI shown settings"
SETTINGS_OF_SHOWN_PACKAGE: JsonDict = {
    "exposeSettings": True,
    "paperSize": "A3",
    "orientation": "LANDSCAPE",
    "cutEmptyChapters": True,
    "cutLocalURLs": True,
}
# It keeps its settings to itself, and the form exports with them all the same
HIDDEN_PACKAGE: str = "UI hidden settings"
SETTINGS_OF_HIDDEN_PACKAGE: JsonDict = {
    "exposeSettings": False,
    "paperSize": "A5",
    "cutEmptyChapters": True,
}
PAPER_SIZE: str = "Paper size:"
ORIENTATION: str = "Orientation:"
TYPED_FILE_NAME: str = "Typed in the form"


class PdfExporterExportFormUiTest(ExportFormUiTestCase):
    """The export form shows the style package picked in it, and exports with what it shows.

    The form holds what a style package says until the user changes it, and builds the request of the
    export from that. A test of the REST API sends the request itself, so it tells nothing of a form
    which shows one thing and sends another, or which drops what the user changed.

    The dialog and the Document Properties sidebar render one form, and each keeps a state of its own,
    so each is driven.
    """

    def setUp(self) -> None:
        super().setUp()
        self._create_style_package(SHOWN_PACKAGE, SETTINGS_OF_SHOWN_PACKAGE)
        self._create_style_package(HIDDEN_PACKAGE, SETTINGS_OF_HIDDEN_PACKAGE)

    def test_dialog_shows_the_settings_of_the_style_package_picked_and_exports_with_them(self) -> None:
        self._check_settings_of_the_picked_package_are_shown_and_exported(IDS_OF_DIALOG)

    def test_document_properties_panel_shows_the_settings_of_the_style_package_picked_and_exports_with_them(self) -> None:
        self._check_settings_of_the_picked_package_are_shown_and_exported(IDS_OF_PANEL)

    def test_dialog_exports_with_the_settings_a_style_package_keeps_to_itself(self) -> None:
        self._check_settings_of_a_package_which_hides_them_are_exported(IDS_OF_DIALOG)

    def test_document_properties_panel_exports_with_the_settings_a_style_package_keeps_to_itself(self) -> None:
        self._check_settings_of_a_package_which_hides_them_are_exported(IDS_OF_PANEL)

    def test_dialog_exports_with_what_the_user_changed(self) -> None:
        self._check_what_the_user_changed_is_exported(IDS_OF_DIALOG)

    def test_document_properties_panel_exports_with_what_the_user_changed(self) -> None:
        self._check_what_the_user_changed_is_exported(IDS_OF_PANEL)

    def test_dialog_names_the_file_as_the_user_typed_it(self) -> None:
        self._check_the_file_is_named_as_typed(IDS_OF_DIALOG)

    def test_document_properties_panel_names_the_file_as_the_user_typed_it(self) -> None:
        self._check_the_file_is_named_as_typed(IDS_OF_PANEL)

    def _check_settings_of_the_picked_package_are_shown_and_exported(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, SHOWN_PACKAGE)
            form: Locator = self._form(page, ids)

            expect(form.locator(f"#{ids}style-package-content")).to_be_visible()
            expect(form.locator(f"#{ids}paper-size-selector")).to_have_value("A3")
            expect(form.locator(f"#{ids}orientation-selector")).to_have_value("LANDSCAPE")
            expect(form.locator(f"#{ids}cut-empty-chapters")).to_be_checked()
            expect(form.locator(f"#{ids}cut-urls")).to_be_checked()
            # What the package does not set is left off
            expect(form.locator(f"#{ids}watermark")).not_to_be_checked()

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual("A3", export.params.get("paperSize"))
        self.assertEqual("LANDSCAPE", export.params.get("orientation"))
        self.assertIs(True, export.params.get("cutEmptyChapters"))
        self.assertIs(True, export.params.get("cutLocalUrls"))
        self.assertIs(False, export.params.get("watermark"))

    def _check_settings_of_a_package_which_hides_them_are_exported(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, HIDDEN_PACKAGE)

            expect(self._form(page, ids).locator(f"#{ids}style-package-content")).to_have_count(0)

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual("A5", export.params.get("paperSize"))
        self.assertIs(True, export.params.get("cutEmptyChapters"))
        # What the package does not set is exported as a new package has it
        self.assertEqual("PORTRAIT", export.params.get("orientation"))

    def _check_what_the_user_changed_is_exported(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, SHOWN_PACKAGE)
            form: Locator = self._form(page, ids)

            self._pick(page, form, PAPER_SIZE, "Letter")
            self._pick(page, form, ORIENTATION, "Portrait")
            form.locator(f"#{ids}cut-empty-chapters").uncheck()
            form.locator(f"#{ids}specific-chapters").check()
            form.locator(f"#{ids}chapters").fill("1, 2")

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual("LETTER", export.params.get("paperSize"))
        self.assertEqual("PORTRAIT", export.params.get("orientation"))
        self.assertIs(False, export.params.get("cutEmptyChapters"))
        self.assertEqual(["1", "2"], export.params.get("chapters"))
        # What the user left alone is exported as the package has it
        self.assertIs(True, export.params.get("cutLocalUrls"))

    def _check_the_file_is_named_as_typed(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._form(page, ids).locator(f"#{ids}filename").fill(TYPED_FILE_NAME)

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        # The form adds the extension the user left out
        self.assertEqual(f"{TYPED_FILE_NAME}.pdf", export.params.get("fileName"))
        self.assertEqual(f"{TYPED_FILE_NAME}.pdf", export.file_name)
