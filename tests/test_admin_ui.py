from __future__ import annotations

from typing import TYPE_CHECKING, cast

from playwright.sync_api import expect

from tests.admin_ui_test_case import ADMINISTRATION, CANCEL, REVERT_TO_REVISION, REVISIONS, SAVE, SAVED, AdminUiTestCase
from tests.constants import PdfExporterFeature
from tests.export_form_ui_test_case import TOAST


if TYPE_CHECKING:
    from playwright.sync_api import Frame, Locator, Page
    from python_sbb_polarion.types import JsonDict


REST_API: str = "/polarion/pdf-exporter/rest/swagger"
# The entries of the menu, by what the address of each ends with: the feature its page is, and the heading of that page.
# The documentation opens on its first article, and the REST API is not a page of the app
ENTRIES: tuple[tuple[str, str | None, str], ...] = (
    ("css", "css", "PDF Exporter: CSS"),
    ("documentation", "quick-start", "Quick start"),
    ("about", "about", "About"),
    ("disclaimer", "disclaimer", "Usage Disclaimer"),
    ("style-package-weights", "style-package-weights", "PDF Exporter: Style Package Weights"),
    ("authorization", "authorization", "PDF Exporter: Authorization"),
    ("header-footer", "header-footer", "PDF Exporter: Header and Footer"),
    ("cover-page", "cover-page", "PDF Exporter: Cover Page"),
    ("localization", "localization", "PDF Exporter: Localization"),
    ("rest-api", None, "REST API"),
    ("filename", "filename", "PDF Exporter: Filename template"),
    ("webhooks", "webhooks", "PDF Exporter: Webhooks"),
    ("style-package", "style-package", "PDF Exporter: Style Packages"),
)

CUSTOM_CSS: str = "#custom-css-input"
DEFAULT_CSS: str = "#default-css-input"
CUSTOM_CSS_ONLY: str = "#disable-default-css"
DEFAULT_CSS_TAB: str = "Default CSS"
INSERT_DEFAULT_CSS: str = "Insert default CSS"
CSS_OF_FIRST_REVISION: str = "h1 { color: rgb(1, 2, 3); }"
CSS_OF_SECOND_REVISION: str = "h1 { color: rgb(4, 5, 6); }"
CSS_TYPED: str = "h2 { color: rgb(7, 8, 9); }"


class PdfExporterAdminUiTest(AdminUiTestCase):
    """The administration of the extension in a browser: every entry of the menu opens its page, and the CSS page edits the CSS.

    The menu is declared to Polarion apart from the pages of the app, and an entry which names a page the app
    does not have opens an empty one.
    """

    def test_each_menu_entry_opens_its_page_in_the_repository(self) -> None:
        self._check_each_entry_opens_its_page(f"/polarion/#/{ADMINISTRATION}", "scope=")

    def test_each_menu_entry_opens_its_page_in_a_project(self) -> None:
        # The page is told the project it is opened in, and reads and saves the settings of that project
        self._check_each_entry_opens_its_page(f"/polarion/#/project/{self.project_id}/{ADMINISTRATION}", f"scope=project%2F{self.project_id}%2F")

    def test_css_page_shows_the_custom_css_which_is_saved(self) -> None:
        self._save_css({"css": CSS_OF_FIRST_REVISION, "disableDefaultCss": False})

        page: Page = self._open_css_page()
        try:
            css_page: Frame = self._frame(page, self._address_of_app("css"))

            expect(css_page.locator(CUSTOM_CSS)).to_have_value(CSS_OF_FIRST_REVISION)
            expect(css_page.locator(CUSTOM_CSS_ONLY)).not_to_be_checked()
        finally:
            page.close()

    def test_css_page_saves_the_custom_css_typed(self) -> None:
        self._save_css({"css": CSS_OF_FIRST_REVISION, "disableDefaultCss": False})

        page: Page = self._open_css_page()
        try:
            css_page: Frame = self._frame(page, self._address_of_app("css"))
            custom_css: Locator = css_page.locator(CUSTOM_CSS)
            # Not before the setting is read: it would replace what was typed. An empty editor tells nothing of that
            expect(custom_css).to_have_value(CSS_OF_FIRST_REVISION)
            custom_css.fill(CSS_TYPED)

            css_page.get_by_title(SAVE).click()

            expect(css_page.locator(TOAST)).to_have_text(SAVED)
        finally:
            page.close()

        saved: JsonDict = self._css_of_project()
        self.assertEqual(CSS_TYPED, saved["css"])
        self.assertFalse(saved["disableDefaultCss"])

    def test_css_page_reverts_what_was_typed_on_cancel(self) -> None:
        self._save_css({"css": CSS_OF_FIRST_REVISION, "disableDefaultCss": False})

        page: Page = self._open_css_page()
        try:
            css_page: Frame = self._frame(page, self._address_of_app("css"))
            custom_css: Locator = css_page.locator(CUSTOM_CSS)
            expect(custom_css).to_have_value(CSS_OF_FIRST_REVISION)
            custom_css.fill(CSS_TYPED)

            css_page.get_by_title(CANCEL).click()
            self._confirm(css_page)

            expect(custom_css).to_have_value(CSS_OF_FIRST_REVISION)
        finally:
            page.close()

        self.assertEqual(CSS_OF_FIRST_REVISION, self._css_of_project()["css"])

    def test_css_page_shows_the_default_css_which_cannot_be_edited(self) -> None:
        default_css: str = self._default_css()

        page: Page = self._open_css_page()
        try:
            css_page: Frame = self._frame(page, self._address_of_app("css"))
            css_page.get_by_text(DEFAULT_CSS_TAB, exact=True).click()

            shown: Locator = css_page.locator(DEFAULT_CSS)
            expect(shown).to_have_value(default_css)
            expect(shown).not_to_be_editable()
        finally:
            page.close()

    def test_css_page_offers_the_default_css_where_the_custom_css_is_to_be_the_only_one(self) -> None:
        self._save_css({"css": CSS_OF_FIRST_REVISION, "disableDefaultCss": False})
        # The default CSS is put in front of the custom CSS, which is kept
        both: str = f"{self._default_css()}\n\n{CSS_OF_FIRST_REVISION}"

        page: Page = self._open_css_page()
        try:
            css_page: Frame = self._frame(page, self._address_of_app("css"))
            custom_css: Locator = css_page.locator(CUSTOM_CSS)
            expect(custom_css).to_have_value(CSS_OF_FIRST_REVISION)
            # Inserting the default CSS means something only once the custom CSS is the only one
            expect(css_page.get_by_role("button", name=INSERT_DEFAULT_CSS)).to_have_count(0)

            css_page.locator(CUSTOM_CSS_ONLY).check()
            # The page asks whether the default CSS is to be put in front of the custom one
            self._confirm(css_page)

            expect(custom_css).to_have_value(both)
            expect(css_page.get_by_role("button", name=INSERT_DEFAULT_CSS)).to_be_visible()

            css_page.get_by_title(SAVE).click()
            expect(css_page.locator(TOAST)).to_have_text(SAVED)
        finally:
            page.close()

        saved: JsonDict = self._css_of_project()
        self.assertTrue(saved["disableDefaultCss"])
        self.assertEqual(both, saved["css"])
        # The custom CSS is a copy of this default CSS, so the page has nothing to warn of
        self.assertFalse(saved.get("defaultChanged", False))

    def test_css_page_reverts_to_a_revision_picked(self) -> None:
        self._save_css({"css": CSS_OF_FIRST_REVISION, "disableDefaultCss": False})
        self._save_css({"css": CSS_OF_SECOND_REVISION, "disableDefaultCss": False})

        page: Page = self._open_css_page()
        try:
            css_page: Frame = self._frame(page, self._address_of_app("css"))
            custom_css: Locator = css_page.locator(CUSTOM_CSS)
            expect(custom_css).to_have_value(CSS_OF_SECOND_REVISION)

            css_page.get_by_title(REVISIONS).click()
            # The latest revision is the first one listed, and the one before it is reverted to
            css_page.get_by_title(REVERT_TO_REVISION).nth(1).click()

            expect(custom_css).to_have_value(CSS_OF_FIRST_REVISION)
        finally:
            page.close()

        # The revision is put into the editor and no more: it is saved when the administrator says so
        self.assertEqual(CSS_OF_SECOND_REVISION, self._css_of_project()["css"])

    def _check_each_entry_opens_its_page(self, administration: str, scope: str) -> None:
        page: Page = self._open_page(f"{administration}/{ENTRIES[0][0]}")
        try:
            for entry, feature, heading in ENTRIES:
                with self.subTest(entry=entry):
                    page.goto(f"{self._server(page)}{administration}/{entry}")
                    address: str = self._address_of_app(feature) if feature else REST_API
                    opened: Frame = self._frame(page, address)

                    expect(opened.locator("h1, h2").first).to_contain_text(heading)
                    if feature:
                        self.assertTrue(opened.url.endswith(scope), opened.url)
        finally:
            page.close()

    def _open_css_page(self) -> Page:
        return self._open_admin_page("css")

    def _save_css(self, data: JsonDict) -> None:
        self._save_setting(PdfExporterFeature.CSS, data)

    def _css_of_project(self) -> JsonDict:
        return self._setting(PdfExporterFeature.CSS)

    def _default_css(self) -> str:
        return cast("str", self._default_setting(PdfExporterFeature.CSS)["css"])
