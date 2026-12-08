from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, cast

from playwright.sync_api import expect

from tests.admin_ui_test_case import AdminUiTestCase
from tests.constants import PdfExporterFeature


if TYPE_CHECKING:
    from playwright.sync_api import Frame, Locator, Page
    from python_sbb_polarion.extensions.pdf_exporter import PolarionPdfExporterApi
    from python_sbb_polarion.types import JsonDict
    from requests import Response


USE_DEFAULT: str = "#use-default-values"
USE_CUSTOM: str = "#use-custom-values"
COPY_FROM: str = "Copy from:"
COPY: str = "Copy"
HEADER_LEFT_SAVED: str = "Saved on the left {{ PROJECT_NAME }}"
FOOTER_RIGHT_SAVED: str = "Saved on the right {{ PAGE_NUMBER }}"
HEADER_CENTER_TYPED: str = "Typed in the center {{ DOCUMENT_TITLE }}"
COVER_HTML_SAVED: str = "<article><p>Saved cover page of {{ DOCUMENT_TITLE }}</p></article>"
COVER_CSS_SAVED: str = "article { color: rgb(1, 2, 3); }"
COVER_CSS_TYPED: str = "article { color: rgb(7, 8, 9); }"
# A template the extension ships, which is not the one the default cover page is
TEMPLATE_TO_COPY: str = "German"
DOCUMENT_NAME_SAVED: str = "Saved $document.moduleName"
REPORT_NAME_TYPED: str = "Typed $page.titleOrName"


class PdfExporterAdminTemplatesUiTest(AdminUiTestCase):
    """The pages which edit templates: the header and footer, the cover page and the names of the files.

    The three are one page over three settings. Each shows the templates of the extension, which cannot be
    edited, until the custom ones are chosen, and then it shows and saves the custom ones.
    """

    def test_header_footer_page_shows_the_default_templates_which_cannot_be_edited(self) -> None:
        default: JsonDict = self._default_setting(PdfExporterFeature.HEADER_FOOTER)

        page: Page = self._open_admin_page("header-footer")
        try:
            app: Frame = self._app(page, "header-footer")

            expect(app.locator(USE_DEFAULT)).to_be_checked()
            for part in ("headerLeft", "headerCenter", "headerRight", "footerLeft", "footerCenter", "footerRight"):
                shown: Locator = app.locator(f"#default-{part}")
                expect(shown).to_have_value(cast("str", default[part]))
                expect(shown).not_to_be_editable()
            # The custom templates are not in use, so there is nothing of them to edit
            expect(app.locator("#custom-headerLeft")).to_have_count(0)
        finally:
            page.close()

    def test_header_footer_page_shows_the_custom_templates_which_are_saved(self) -> None:
        self._save_custom(PdfExporterFeature.HEADER_FOOTER, headerLeft=HEADER_LEFT_SAVED, footerRight=FOOTER_RIGHT_SAVED)

        page: Page = self._open_admin_page("header-footer")
        try:
            app: Frame = self._app(page, "header-footer")

            expect(app.locator("#custom-headerLeft")).to_have_value(HEADER_LEFT_SAVED)
            expect(app.locator("#custom-footerRight")).to_have_value(FOOTER_RIGHT_SAVED)
            expect(app.locator(USE_CUSTOM)).to_be_checked()
        finally:
            page.close()

    def test_header_footer_page_saves_the_custom_templates_typed(self) -> None:
        self._save_custom(PdfExporterFeature.HEADER_FOOTER, headerLeft=HEADER_LEFT_SAVED)

        page: Page = self._open_admin_page("header-footer")
        try:
            app: Frame = self._app(page, "header-footer")
            # Not before the setting is read: it would replace what was typed
            expect(app.locator("#custom-headerLeft")).to_have_value(HEADER_LEFT_SAVED)
            app.locator("#custom-headerCenter").fill(HEADER_CENTER_TYPED)

            self._save(app)
        finally:
            page.close()

        saved: JsonDict = self._setting(PdfExporterFeature.HEADER_FOOTER)
        self.assertEqual(HEADER_CENTER_TYPED, saved["headerCenter"])
        # The parts which were not touched are saved as they were
        self.assertEqual(HEADER_LEFT_SAVED, saved["headerLeft"])
        self.assertTrue(saved["useCustomValues"])

    def test_header_footer_page_saves_which_templates_are_in_use(self) -> None:
        page: Page = self._open_admin_page("header-footer")
        try:
            app: Frame = self._app(page, "header-footer")
            expect(app.locator(USE_DEFAULT)).to_be_checked()
            expect(app.locator("#default-headerLeft")).not_to_have_value("")

            app.locator(USE_CUSTOM).check()
            # The page turns to the templates which are in use now
            app.locator("#custom-headerLeft").fill(HEADER_LEFT_SAVED)

            self._save(app)
        finally:
            page.close()

        saved: JsonDict = self._setting(PdfExporterFeature.HEADER_FOOTER)
        self.assertTrue(saved["useCustomValues"])
        self.assertEqual(HEADER_LEFT_SAVED, saved["headerLeft"])

    def test_cover_page_page_shows_the_custom_cover_page_which_is_saved(self) -> None:
        self._save_custom(PdfExporterFeature.COVER_PAGE, templateHtml=COVER_HTML_SAVED, templateCss=COVER_CSS_SAVED)

        page: Page = self._open_admin_page("cover-page")
        try:
            app: Frame = self._app(page, "cover-page")

            expect(app.locator("#custom-templateHtml")).to_have_value(COVER_HTML_SAVED)
            expect(app.locator("#custom-templateCss")).to_have_value(COVER_CSS_SAVED)
            expect(app.locator(USE_CUSTOM)).to_be_checked()
        finally:
            page.close()

    def test_cover_page_page_saves_the_custom_cover_page_typed(self) -> None:
        self._save_custom(PdfExporterFeature.COVER_PAGE, templateHtml=COVER_HTML_SAVED, templateCss=COVER_CSS_SAVED)

        page: Page = self._open_admin_page("cover-page")
        try:
            app: Frame = self._app(page, "cover-page")
            css: Locator = app.locator("#custom-templateCss")
            expect(css).to_have_value(COVER_CSS_SAVED)
            css.fill(COVER_CSS_TYPED)

            self._save(app)
        finally:
            page.close()

        saved: JsonDict = self._setting(PdfExporterFeature.COVER_PAGE)
        self.assertEqual(COVER_CSS_TYPED, saved["templateCss"])
        self.assertEqual(COVER_HTML_SAVED, saved["templateHtml"])

    def test_cover_page_page_copies_a_template_of_the_extension(self) -> None:
        self._save_custom(PdfExporterFeature.COVER_PAGE, templateHtml=COVER_HTML_SAVED, templateCss=COVER_CSS_SAVED)
        template: JsonDict = self._template_of_cover_page(TEMPLATE_TO_COPY)

        page: Page = self._open_admin_page("cover-page")
        try:
            app: Frame = self._app(page, "cover-page")
            html: Locator = app.locator("#custom-templateHtml")
            expect(html).to_have_value(COVER_HTML_SAVED)

            self._choose(app, COPY_FROM, TEMPLATE_TO_COPY)
            app.get_by_role("button", name=COPY, exact=True).click()
            # The custom cover page is replaced, which the page asks about
            self._confirm(app)

            expect(html).to_have_value(cast("str", template["templateHtml"]))
            expect(app.locator("#custom-templateCss")).to_have_value(cast("str", template["templateCss"]))
        finally:
            page.close()

        # The copy is put into the editors and no more: it is saved when the administrator says so
        self.assertEqual(COVER_HTML_SAVED, self._setting(PdfExporterFeature.COVER_PAGE)["templateHtml"])

    def test_filename_page_shows_the_custom_templates_which_are_saved(self) -> None:
        self._save_custom(PdfExporterFeature.FILENAME_TEMPLATE, documentNameTemplate=DOCUMENT_NAME_SAVED)

        page: Page = self._open_admin_page("filename")
        try:
            app: Frame = self._app(page, "filename")

            expect(app.locator("#custom-documentNameTemplate")).to_have_value(DOCUMENT_NAME_SAVED)
            expect(app.locator(USE_CUSTOM)).to_be_checked()
        finally:
            page.close()

    def test_filename_page_saves_the_custom_templates_typed(self) -> None:
        self._save_custom(PdfExporterFeature.FILENAME_TEMPLATE, documentNameTemplate=DOCUMENT_NAME_SAVED)

        page: Page = self._open_admin_page("filename")
        try:
            app: Frame = self._app(page, "filename")
            expect(app.locator("#custom-documentNameTemplate")).to_have_value(DOCUMENT_NAME_SAVED)
            app.locator("#custom-reportNameTemplate").fill(REPORT_NAME_TYPED)

            self._save(app)
        finally:
            page.close()

        saved: JsonDict = self._setting(PdfExporterFeature.FILENAME_TEMPLATE)
        self.assertEqual(REPORT_NAME_TYPED, saved["reportNameTemplate"])
        self.assertEqual(DOCUMENT_NAME_SAVED, saved["documentNameTemplate"])

    def _save_custom(self, feature: str, **templates: str) -> None:
        """Save custom templates over the default ones, and say they are the ones in use."""
        data: JsonDict = self._default_setting(feature)
        data.update(templates)
        data["useCustomValues"] = True
        self._save_setting(feature, data)

    def _template_of_cover_page(self, template: str) -> JsonDict:
        api: PolarionPdfExporterApi = self._api()
        url: str = f"{api.rest_api_url}/settings/{PdfExporterFeature.COVER_PAGE}/templates/{template}/content"
        read: Response = api.polarion_connection.api_request_get(url)
        self.assertEqual(HTTPStatus.OK, read.status_code, read.text)
        return read.json()
