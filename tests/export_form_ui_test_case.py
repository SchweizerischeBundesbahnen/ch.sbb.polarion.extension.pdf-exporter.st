from __future__ import annotations

import json
import os
import unittest
from http import HTTPStatus
from typing import TYPE_CHECKING, ClassVar, NamedTuple, cast

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect
from python_sbb_polarion.testing.ui_test_case import UiTestCase
from python_sbb_polarion.types import MediaType
from python_sbb_polarion.util import abs_path
from python_sbb_polarion.util.argparse import get_script_arguments

from tests import appearance_support
from tests.pdf_exporter_test_case import PdfExporterTestCase


if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable
    from pathlib import Path

    from playwright.sync_api import Download, Frame, Locator, Page, Request, Route
    from python_sbb_polarion.extensions.pdf_exporter import PolarionPdfExporterApi
    from python_sbb_polarion.types import JsonDict
    from requests import Response


# Around the round corners of a dialog, and through its edges where it starts between two pixels, the page shows.
# What is behind a dialog is not the same on every server, so a picture of a dialog is taken with the page covered
PAGE_BEHIND_COVERED: str = "dialog::backdrop { background: rgb(255, 255, 255) !important; }"
# The dialog of several items offers to merge them where the server has a bulk processing service, which not every
# server has. A picture of that dialog is taken without the offer, so that it is the same with the service and without
MERGE_NOT_OFFERED: str = ".pdf-section:has(#popup-merge-into-single-pdf) { display: none !important; }"
# The dialog offers the webhooks only where the server has them enabled, which is not what its picture is about.
# The row stays where it is and is not drawn, so the rows around it do not move
WEBHOOKS_NOT_OFFERED: str = ".property-wrapper:has(#popup-webhooks-checkbox) { visibility: hidden !important; }"
EXPORT_BUTTON_OF_TOOLBAR: str = "Export to PDF"
# What the run asks of the `appearance` setting, so the button is reachable on a live report and on a wiki page
TOOLBARS_KEPT_OPEN: JsonDict = {"liveReportAutoExpandTools": True, "classicWikiAutoExpandTools": True}
EXPORT_BUTTON_OF_DIALOG: str = "Export"
# The button of the pdf-exporter section of the Document Properties sidebar
EXPORT_BUTTON_OF_PANEL: str = "#export-pdf"
SHOW_SIDEBAR_BUTTON: str = "Show Sidebar"
DOCUMENT_PROPERTIES_MENU_ITEM: str = ".polarion-MenuButton-Label:visible"
DOCUMENT_PROPERTIES: str = "Document Properties"
# How long a sidebar the user has pinned takes to show after the document
PINNED_SIDEBAR_TIMEOUT_MS: int = 10000
CONVERT_JOBS_PATH: str = "/pdf-exporter/rest/internal/convert/jobs"
EXPORT_TIMEOUT_MS: int = 120000
# The section of the pdf-exporter in the Document Properties sidebar
PANEL: str = "#pdf-exporter-panel"
# What the ids of the form start with in the dialog. In the sidebar they start with nothing
IDS_OF_DIALOG: str = "popup-"
IDS_OF_PANEL: str = ""
STYLE_PACKAGE: str = "Style package:"
# What the form reports with
TOAST: str = "[data-sonner-toast]"
# What Polarion lays over the page while a dialog of its own is shown: nothing under it can be clicked
GLASS_OF_POLARION_DIALOG: str = ".polarion-ClientDialog-Glass"
# The consent to the collection of usage data, which Polarion asks an administrator for until it is answered
CONSENT_DIALOG: str = "Product Excellence Program"
DECLINE_OF_CONSENT_DIALOG: str = "DECLINE"
SAVE_OF_CONSENT_DIALOG: str = "Save"
# A dialog of Polarion, the glass under it apart
POLARION_DIALOG: str = "[class*='Dialog']:not([class*='Glass'])"
# What the dialogs of Polarion shown on the page say, the glass apart
TEXT_OF_POLARION_DIALOGS: str = """() => [...document.querySelectorAll('[class*="Dialog"]')]
    .filter(element => !String(element.getAttribute('class')).includes('Glass') && element.getClientRects().length > 0)
    .map(element => element.innerText.trim())
    .filter(Boolean)
    .slice(0, 3)
    .join(' | ')
    .slice(0, 1000)"""


# The rows of the form which are offered for some kinds of items and not for others, by the id of their checkbox
ROWS_OF_SOME_KINDS: tuple[str, ...] = (
    "fit-to-page",
    "render-comments",
    "cut-empty-chapters",
    "cut-empty-wi-attributes",
    "mark-referenced-workitems",
    "custom-list-styles",
    "specific-chapters",
    "metadata-fields",
    "localization",
    "selected-roles",
    "work-items-query",
    "download-attachments",
)
# A row every kind of item is offered: the settings of the style package are shown once it is there
ROW_OF_EVERY_KIND: str = "watermark"
# Where Polarion renders a wiki page: an iframe of the page, which the button is put into from outside
WIKI_VIEW_PATH: str = "/polarion/wiki/bin/view/"
EXPORT_BUTTON_OF_WIKI_PAGE: str = "#pdf-exporter-wiki-toolbar-injected [role=button]"
WIKI_PAGE_HAS_EXPORT_BUTTON: str = """() => [...document.querySelectorAll('iframe')].some(frame => {
    try {
        return frame.contentWindow.location.pathname.startsWith('/polarion/wiki/bin/view/')
            && !!frame.contentDocument.getElementById('pdf-exporter-wiki-toolbar-injected');
    } catch {
        return false;
    }
})"""


class Export(NamedTuple):
    """What an export through the form asked for, and the file the browser saved."""

    params: JsonDict
    file: bytes
    file_name: str


class PolarionPageTestCase(UiTestCase):
    """Opens the pages of Polarion for the tests in a browser."""

    expected_folder = abs_path("../test-data/expected")
    output_folder = abs_path("../test-data/output")

    @classmethod
    def setUpClass(cls) -> None:
        # The browser logs in as a user, which a run with a token alone cannot do
        arguments: argparse.Namespace = get_script_arguments()
        if not (os.environ.get("APP_USERNAME") or arguments.app_username) or not (os.environ.get("APP_PASSWORD") or arguments.app_password):
            raise unittest.SkipTest("the UI tests need a user to log in with: --app_username and --app_password, or APP_USERNAME and APP_PASSWORD")
        super().setUpClass()
        cls._keep_the_toolbars_open()

    @classmethod
    def _keep_the_toolbars_open(cls) -> None:
        """Ask the server to keep the tools toolbars of a live report and of a wiki page open.

        Polarion closes both on every page open, and the button of the extension is injected into them, so a
        case which clicks it on those pages needs them open. Until 13.14 the scriptInjection properties of the
        server carried data-expand-tools; now the `appearance` setting does. The Default Repository is left as
        it was found, since it is the setting every project of the server reads.
        """
        api: PolarionPdfExporterApi = cls.create_extension_api("pdf-exporter")
        before: JsonDict | None = appearance_support.stored(api, appearance_support.GLOBAL_SCOPE)
        cls.addClassCleanup(appearance_support.put_back, api, appearance_support.GLOBAL_SCOPE, before)
        content: JsonDict = before if before is not None else appearance_support.defaults(api)
        appearance_support.save(api, appearance_support.GLOBAL_SCOPE, {**content, **TOOLBARS_KEPT_OPEN})

    def _open_page(self, path: str) -> Page:
        """Open a page of Polarion, and take the dialogs of Polarion which are shown over it out of the way.

        Such a dialog fails every click on the page with a timeout which names the glass and nothing else.
        The consent a new server asks its first user for is declined. Of any other dialog what it says is
        printed, and a picture of the page is saved to the output folder.
        """
        page: Page = self.ui_browser.open_page(path)
        told: list[str] = []
        # The glass may stay after the handler, where the dialog is one which is only told of
        page.add_locator_handler(page.locator(GLASS_OF_POLARION_DIALOG).first, lambda: self._handle_polarion_dialog(page, told), no_wait_after=True)
        return page

    def _handle_polarion_dialog(self, page: Page, told: list[str]) -> None:
        consent: Locator = page.locator(POLARION_DIALOG, has_text=CONSENT_DIALOG).first
        decline: Locator = consent.get_by_text(DECLINE_OF_CONSENT_DIALOG, exact=True)
        if decline.count() > 0:
            # The answer is one of two radio buttons, and the dialog takes it with its button
            decline.first.click()
            consent.get_by_text(SAVE_OF_CONSENT_DIALOG, exact=True).first.click()
            page.locator(GLASS_OF_POLARION_DIALOG).first.wait_for(state="hidden")
            return
        # Once for a page: the dialog is left as it is, so it would be told of before every click
        if not told:
            name: str = f"{self.id().rsplit('.', maxsplit=1)[-1]}_polarion_dialog"
            told.append(name)
            page.screenshot(path=self.output_image(name))
            print(f"Polarion shows a dialog over the page, see {name}.png: {page.evaluate(TEXT_OF_POLARION_DIALOGS)!r}")  # noqa: T201


class ExportFormUiTestCase(PolarionPageTestCase, PdfExporterTestCase):  # ty: ignore[invalid-generic-class]
    """What the tests of the export form in a browser share: the two places it is shown in, and an export through it.

    The form is in the "Export to PDF" dialog of the toolbar and in the Document Properties sidebar.
    The two are one component, and each reads the page and reports on its own, so a test names the one it drives.
    """

    _style_packages: ClassVar[list[str]]

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._style_packages = []

    def _document_path(self, location_path: str) -> str:
        return f"/polarion/#/project/{self.project_id}/wiki/{location_path}"

    def _show_dialog(self, page: Page) -> Locator:
        """Open the "Export to PDF" dialog and return its export button."""
        page.get_by_title(EXPORT_BUTTON_OF_TOOLBAR).first.click()
        export_button: Locator = page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True)
        # The dialog has read what it shows once its button is enabled
        expect(export_button).to_be_enabled()
        return export_button

    def _show_panel(self, page: Page) -> Locator:
        """Show the Document Properties sidebar, unless the user has it pinned, and return its export button."""
        # The toolbar is there when the document is, and the sidebar is shown from it
        page.get_by_title(EXPORT_BUTTON_OF_TOOLBAR).first.wait_for()
        export_button: Locator = page.locator(EXPORT_BUTTON_OF_PANEL)
        try:
            export_button.wait_for(state="visible", timeout=PINNED_SIDEBAR_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            page.get_by_title(SHOW_SIDEBAR_BUTTON).first.click()
            page.locator(DOCUMENT_PROPERTIES_MENU_ITEM, has_text=DOCUMENT_PROPERTIES).first.click()
        expect(export_button).to_be_enabled()
        return export_button

    @staticmethod
    def _show_dialog_of_wiki_page(page: Page) -> Locator:
        """Open the "Export to PDF" dialog of a wiki page and return its export button."""
        page.wait_for_function(WIKI_PAGE_HAS_EXPORT_BUTTON)
        # The frame is told by its address, as the frames of Polarion have no names to tell them by
        wiki_page: Frame = next(frame for frame in page.frames if WIKI_VIEW_PATH in frame.url)
        wiki_page.locator(EXPORT_BUTTON_OF_WIKI_PAGE).click()
        export_button: Locator = page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True)
        expect(export_button).to_be_enabled()
        return export_button

    @staticmethod
    def _rows_offered(form: Locator, ids: str) -> set[str]:
        """The rows of the form which depend on the kind of the item, as the form shown offers them."""
        # Not before the settings of the style package are there, or no row would be
        expect(form.locator(f"#{ids}{ROW_OF_EVERY_KIND}")).to_be_visible()
        return {row for row in ROWS_OF_SOME_KINDS if form.locator(f"#{ids}{row}").count() > 0}

    def _show(self, page: Page, ids: str) -> Locator:
        """Show the form whose ids start with the given prefix and return its export button."""
        return self._show_dialog(page) if ids == IDS_OF_DIALOG else self._show_panel(page)

    @staticmethod
    def _form(page: Page, ids: str) -> Locator:
        return page.get_by_role("dialog") if ids == IDS_OF_DIALOG else page.locator(PANEL)

    @staticmethod
    def _pick(page: Page, form: Locator, dropdown: str, option: str) -> None:
        """Pick an option of a dropdown of the form, as a user does: the list opens on a click and closes on the choice."""
        form.get_by_role("combobox", name=dropdown, exact=True).click()
        page.get_by_role("option", name=option, exact=True).click()

    def _pick_style_package(self, page: Page, ids: str, name: str) -> None:
        """Pick a style package and wait until the form has read it."""
        form: Locator = self._form(page, ids)
        self._pick(page, form, STYLE_PACKAGE, name)
        expect(form.locator(f"#{ids}style-package-select")).to_have_value(name)
        expect(self._export_button(page, ids)).to_be_enabled()

    @staticmethod
    def _export_button(page: Page, ids: str) -> Locator:
        return page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True) if ids == IDS_OF_DIALOG else page.locator(EXPORT_BUTTON_OF_PANEL)

    def _export_through(self, page: Page, click_export: Callable[[], None], name: str | None = None) -> Export:
        """Export with the click given, and return what the form asked for and the file the browser saved.

        Args:
            page: The page of the document
            click_export: The click on the export button of the form
            name: What the saved file is named in the output folder, the name of the test by default
        """
        with (
            page.expect_request(lambda request: request.method == "POST" and request.url.endswith(CONVERT_JOBS_PATH)) as convert_request,
            page.expect_download(timeout=EXPORT_TIMEOUT_MS) as download,
        ):
            click_export()
        request: Request = convert_request.value
        export_params: JsonDict = json.loads(request.post_data or "{}")
        saved: Download = download.value
        pdf_path: Path = self.output_folder / f"{name or self.id().rsplit('.', maxsplit=1)[-1]}.pdf"
        saved.save_as(pdf_path)
        return Export(export_params, pdf_path.read_bytes(), saved.suggested_filename)

    @staticmethod
    def _fail_exports(page: Page, message: str) -> list[str]:
        """Answer every export the page starts with an error, and return the list its requests are added to.

        The form is what is tested, and it reports what the server answered, so the answer is given here:
        a server made to fail for real would fail for a reason of its own, in words which change.
        """
        requests: list[str] = []

        def fail(route: Route) -> None:
            requests.append(route.request.url)
            route.fulfill(status=HTTPStatus.INTERNAL_SERVER_ERROR, content_type=MediaType.JSON, body=json.dumps({"message": message}))

        page.route(f"**{CONVERT_JOBS_PATH}", fail)
        return requests

    def _create_style_package(self, name: str, settings: JsonDict) -> str:
        """Save a style package of the project, which every document of it is offered, and delete it after the class."""
        # The test case of the UI comes first among the bases and knows of no extension, so the type of the API is named here
        api: PolarionPdfExporterApi = cast("PolarionPdfExporterApi", self.api())
        saved: Response = api.save_style_package(name, settings, self.scope)
        self.assertEqual(HTTPStatus.NO_CONTENT, saved.status_code, saved.text)
        if name not in self.__class__._style_packages:
            self.__class__._style_packages.append(name)
            # After the class and not after the test: the form of a later test would otherwise offer a package which is gone
            self.__class__.addClassCleanup(api.delete_style_package, name, self.scope)
        return name

    def _assert_looks_as_expected(self, form: Locator, name: str, covered: Locator | None = None, style: str | None = None) -> None:
        """Compare a picture of the form as the browser shows it with the expected one.

        What differs is saved next to the picture taken. With UPDATE_SNAPSHOTS=1 the picture taken
        replaces the expected one instead.

        Args:
            form: What is taken a picture of
            name: The name of the expected picture, without its extension
            covered: What is painted over in the picture, as it differs from server to server
            style: A stylesheet the picture is taken with, such as PAGE_BEHIND_COVERED for a dialog
        """
        form.screenshot(path=self.output_image(name), animations="disabled", caret="hide", mask=[covered] if covered else None, style=style)
        self.assert_image_matches_expected(name)
