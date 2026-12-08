from __future__ import annotations

from typing import TYPE_CHECKING

from playwright.sync_api import expect

from tests.admin_ui_test_case import AdminUiTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Frame, Locator, Page


REST_API: str = "/polarion/pdf-exporter/rest/swagger"
# The articles of the documentation, in the order the page lists them
ARTICLES: tuple[tuple[str, str], ...] = (
    ("Quick Start", "quick-start"),
    ("User Guide", "user-guide"),
    ("Configuration", "configuration"),
    ("Limitations", "limitations"),
    ("Upgrade", "upgrade"),
)
MODULE: str = "ch.sbb.polarion.extension.pdf_exporter"


class PdfExporterAdminHelpUiTest(AdminUiTestCase):
    """The pages which tell of the extension and change nothing: About, the disclaimer, the documentation and the REST API.

    What they show is made when the extension is built, apart from the pages, so a page can be there with
    nothing in it.
    """

    def test_about_page_shows_the_extension_which_is_installed(self) -> None:
        page: Page = self._open_admin_page("about")
        try:
            app: Frame = self._app(page, "about")

            # The manifest of the bundle which answers, and the readme it was built with
            manifest: Locator = app.locator("table.about-table").first
            expect(manifest.locator("tr", has_text="Automatic-Module-Name")).to_contain_text(MODULE)
            expect(manifest.locator("tr", has_text="Bundle-Version").locator("td").nth(1)).not_to_be_empty()
            expect(app.locator("article")).to_contain_text("Polarion ALM extension to convert Documents to PDF files")
            # The properties of the extension, each with what it is set to
            expect(app.locator("body")).to_contain_text("ch.sbb.polarion.extension.pdf-exporter.weasyprint.service")
        finally:
            page.close()

    def test_disclaimer_page_shows_the_disclaimer(self) -> None:
        page: Page = self._open_admin_page("disclaimer")
        try:
            app: Frame = self._app(page, "disclaimer")

            expect(app.locator("article")).to_contain_text("No guarantee of fidelity")
        finally:
            page.close()

    def test_documentation_opens_each_of_its_articles(self) -> None:
        page: Page = self._open_admin_page("documentation")
        try:
            app: Frame = self._app(page, ARTICLES[0][1])
            for title, feature in ARTICLES:
                with self.subTest(article=title):
                    app.locator(".docs-nav").get_by_role("link", name=title, exact=True).click()

                    expect(app.locator(".docs-breadcrumb-current")).to_have_text(title)
                    expect(app.locator(".docs-nav-link-active")).to_have_text(title)
                    self.assertIn(f"feature={feature}&", app.url)
                    # An article which was not built leaves the page with its menu and nothing to read
                    expect(app.locator("h1").first).not_to_be_empty()
        finally:
            page.close()

    def test_rest_api_page_lists_the_endpoints(self) -> None:
        page: Page = self._open_admin_page("rest-api")
        try:
            swagger: Frame = self._frame(page, REST_API)

            expect(swagger.get_by_text("/api/configuration/weasyprint", exact=True)).to_be_visible()
        finally:
            page.close()
