"""What the `appearance` setting draws on the three toolbars, and which scope decides it.

The extension injects its "Export to PDF" buttons from the plugin, into the main portal page, and reads
per project from this setting which of them to draw. Nothing of that is in the HTML the server sends, so
only a browser tells whether a flag reached the page.

Each case walks one flag through the three states an administrator sees: on in the Default Repository,
off there, and on in the project while the Default Repository still says off. A project without a setting
of its own reads the Default Repository one, so the third state is what proves the override.

The five flags are read in two different ways, because a flag which is off leaves two different pages:

- a button flag off means the injector never builds the button, so its element is absent;
- an expand flag off leaves Polarion's own toolbar closed. On a live report the button is then never
  injected either, because the toolbar it goes into is not on the page; on a wiki page the button is
  put into the closed menubar, so its element is there and not visible.

So an expand flag is read from Polarion's own control rather than from the button: the live report keeps
the "Expand Tools" control until the toolbar is open, and the wiki page shows the button only once the
menubar is. The other flag of the pair is held on throughout, since neither surface shows a button whose
own flag is off.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, cast
from urllib.parse import quote

from playwright.sync_api import expect

from tests import appearance_support
from tests.export_form_ui_test_case import WIKI_VIEW_PATH, PolarionPageTestCase
from tests.pdf_exporter_test_case import PdfExporterTestCase


if TYPE_CHECKING:
    from collections.abc import Callable

    from playwright.sync_api import Frame, Page
    from python_sbb_polarion.extensions.pdf_exporter import PolarionPdfExporterApi
    from python_sbb_polarion.types import JsonDict
    from requests import Response


GLOBAL_SCOPE: str = appearance_support.GLOBAL_SCOPE

# The pages of the project of the tests, one per surface
LIVE_DOC: str = "Specification/Administration Specification"
LIVE_REPORT: str = "Specification/Epic Statistics"
WIKI_PAGE: str = "Specification/Test Wiki page"

# The elements the injector marks its buttons with. They keep the ids of the scriptInjection injectors of v13
LIVE_DOC_BUTTON: str = "#pdf-exporter-toolbar-injected"
LIVE_REPORT_BUTTON: str = "#pdf-exporter-rp-toolbar-injected"
WIKI_BUTTON: str = "#pdf-exporter-wiki-toolbar-injected"

# Polarion's own toolbar of a document, which the button is injected into. It is there without the button,
# so it says the page has rendered and an absent button is the setting rather than a page still loading.
# Not the dleToolBarTable class: that one belongs to the toolbar engine, so a server which carries only
# this extension has none of it once the button is off, and the wait would be for something never drawn
DLE_TOOLBAR: str = ".polarion-dle-ToolbarPanel"
# Polarion's control which opens the tools toolbar of a live report. Polarion removes it once the toolbar is open
EXPAND_TOOLS: str = ".polarion-rpe-expandTools"
# A native button of the wiki toolbar. It is in the markup whether the menubar is open or closed, so it says
# the wiki page has rendered
WIKI_REFRESH: str = "Refresh"

# Polarion renders a document, a report or a wiki page in seconds, and the injector draws into what it renders
RENDER_TIMEOUT_MS: int = 60000

# Every flag on, which each case takes one flag out of. The defaults of the feature turn the three buttons on
# and both expand options off, so a case which wants a toolbar open has to ask for it
ALL_ON: JsonDict = {
    "liveDocButton": True,
    "liveReportButton": True,
    "liveReportAutoExpandTools": True,
    "classicWikiButton": True,
    "classicWikiAutoExpandTools": True,
}


class PdfExporterAppearanceUiTest(PolarionPageTestCase, PdfExporterTestCase):  # ty: ignore[invalid-generic-class]
    """Each flag of the `appearance` setting, through the Default Repository and through the project."""

    def setUp(self) -> None:
        super().setUp()
        # Read before anything is saved, and put back after the case: the Default Repository setting is the
        # one every project of the server reads. Without a stored one the feature answers its own defaults,
        # so there is nothing to put back and the setting a case saved is deleted instead
        before: JsonDict | None = appearance_support.stored(self._api(), GLOBAL_SCOPE)
        self.addCleanup(appearance_support.put_back, self._api(), GLOBAL_SCOPE, before)
        self.addCleanup(self._delete_project_setting)

    def test_the_button_of_a_document_follows_the_setting(self) -> None:
        self._check_flag("liveDocButton", self._assert_document_button)

    def test_the_button_of_a_live_report_follows_the_setting(self) -> None:
        self._check_flag("liveReportButton", self._assert_live_report_button)

    def test_the_tools_toolbar_of_a_live_report_is_kept_open_by_the_setting(self) -> None:
        self._check_flag("liveReportAutoExpandTools", self._assert_live_report_toolbar_is_open)

    def test_the_button_of_a_wiki_page_follows_the_setting(self) -> None:
        self._check_flag("classicWikiButton", self._assert_wiki_button_is_there)

    def test_the_menubar_of_a_wiki_page_is_kept_open_by_the_setting(self) -> None:
        self._check_flag("classicWikiAutoExpandTools", self._assert_wiki_button_is_shown)

    def _check_flag(self, flag: str, assert_applied: Callable[[bool], None]) -> None:
        """Walk one flag through the Default Repository and the project, as an administrator does."""
        self._save(GLOBAL_SCOPE, **{flag: True})
        assert_applied(True)

        self._save(GLOBAL_SCOPE, **{flag: False})
        assert_applied(False)

        # The Default Repository still says off, so what the page shows now is the setting of the project
        self._save(self.scope, **{flag: True})
        assert_applied(True)

    def _assert_document_button(self, applied: bool) -> None:
        page: Page = self._open_page(self._page_path(LIVE_DOC))
        try:
            if applied:
                expect(page.locator(LIVE_DOC_BUTTON)).to_be_visible(timeout=RENDER_TIMEOUT_MS)
            else:
                expect(page.locator(DLE_TOOLBAR).first).to_be_visible(timeout=RENDER_TIMEOUT_MS)
                expect(page.locator(LIVE_DOC_BUTTON)).to_have_count(0)
        finally:
            page.close()

    def _assert_live_report_button(self, applied: bool) -> None:
        page: Page = self._open_page(self._page_path(LIVE_REPORT))
        try:
            if applied:
                expect(page.locator(LIVE_REPORT_BUTTON)).to_be_visible(timeout=RENDER_TIMEOUT_MS)
            else:
                # Polarion keeps the control while the toolbar is closed, and the setting asked for it to be
                # open: the injector opens it only for a button it draws, so this says the button is not drawn
                expect(page.locator(EXPAND_TOOLS)).to_be_visible(timeout=RENDER_TIMEOUT_MS)
                expect(page.locator(LIVE_REPORT_BUTTON)).to_have_count(0)
        finally:
            page.close()

    def _assert_live_report_toolbar_is_open(self, applied: bool) -> None:
        """Read the setting from the control which opens the toolbar, since the button is in that toolbar.

        A closed toolbar is not told apart from one which is about to be opened by looking at the control: it
        is there in both, for a moment. So the closed one is opened by hand instead. Where the setting opened
        it the control is gone, and the click finds nothing to open.
        """
        page: Page = self._open_page(self._page_path(LIVE_REPORT))
        try:
            if applied:
                # Polarion removes the control once the toolbar is open, and the button says it is open
                expect(page.locator(LIVE_REPORT_BUTTON)).to_be_visible(timeout=RENDER_TIMEOUT_MS)
                expect(page.locator(EXPAND_TOOLS)).to_have_count(0)
            else:
                page.locator(EXPAND_TOOLS).click(timeout=RENDER_TIMEOUT_MS)
                expect(page.locator(LIVE_REPORT_BUTTON)).to_be_visible(timeout=RENDER_TIMEOUT_MS)
        finally:
            page.close()

    def _assert_wiki_button_is_there(self, applied: bool) -> None:
        page: Page = self._open_page(self._page_path(WIKI_PAGE))
        try:
            wiki_page: Frame = self._wiki_frame(page)
            if applied:
                expect(wiki_page.locator(WIKI_BUTTON)).to_be_visible(timeout=RENDER_TIMEOUT_MS)
            else:
                expect(wiki_page.locator(WIKI_BUTTON)).to_have_count(0)
        finally:
            page.close()

    def _assert_wiki_button_is_shown(self, applied: bool) -> None:
        page: Page = self._open_page(self._page_path(WIKI_PAGE))
        try:
            wiki_page: Frame = self._wiki_frame(page)
            # The button is put into the menubar either way, and a closed menubar does not show it
            expect(wiki_page.locator(WIKI_BUTTON)).to_have_count(1, timeout=RENDER_TIMEOUT_MS)
            if applied:
                expect(wiki_page.locator(WIKI_BUTTON)).to_be_visible()
            else:
                expect(wiki_page.locator(WIKI_BUTTON)).to_be_hidden()
        finally:
            page.close()

    def _wiki_frame(self, page: Page) -> Frame:
        """The frame Polarion renders a wiki page in, once the page has rendered its own toolbar."""
        wiki_page: Frame = self.ui_browser.find_frame(page, url_pattern=WIKI_VIEW_PATH)
        expect(wiki_page.get_by_title(WIKI_REFRESH)).to_have_count(1, timeout=RENDER_TIMEOUT_MS)
        return wiki_page

    def _api(self) -> PolarionPdfExporterApi:
        # The test case of the UI comes first among the bases and knows of no extension, so the type is named here
        return cast("PolarionPdfExporterApi", self.api())

    def _page_path(self, location_path: str) -> str:
        return f"/polarion/#/project/{self.project_id}/wiki/{quote(location_path)}"

    def _save(self, scope: str, **flags: bool) -> None:
        response: Response = appearance_support.save(self._api(), scope, {**ALL_ON, **flags})
        self.assertEqual(HTTPStatus.NO_CONTENT, response.status_code, response.text)

    def _delete_project_setting(self) -> None:
        """Take the setting of the project away, so the project reads the Default Repository again.

        The project of the tests starts without one, and inheriting is the absence of a file rather than a flag.
        """
        appearance_support.put_back(self._api(), self.scope, None)
