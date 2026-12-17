"""The "Export to PDF" button of a Classic Wiki Page opened at an older revision from its history.

Polarion shows the older revision in the wiki iframe on `/polarion/wiki/bin/viewrev/...?rev=`, with "Show Current"
in its toolbar instead of "Edit". The address of the main page stays the one of the latest revision, so only the
iframe names the revision. The button was not drawn there, and a dialog which read the main page alone exported
the latest revision without an error.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote, quote_plus, urljoin

from playwright.sync_api import expect

from tests.collection_test_case import pdf_text
from tests.export_form_ui_test_case import EXPORT_BUTTON_OF_DIALOG, EXPORT_BUTTON_OF_WIKI_PAGE, ExportFormUiTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Frame, Locator, Page

    from tests.export_form_ui_test_case import Export


SPACE: str = "Specification"
NAME: str = "Revision Export"
# What the project template holds, and what the test saves over it
TEXT_OF_OLDER_REVISION: str = "Text of the older revision"
TEXT_OF_LATEST_REVISION: str = "Text of the latest revision"
# The toolbar button of an older revision which goes back to the latest one. A page view at its latest revision has none
SHOW_CURRENT: str = "#history_back"
# Polarion renders a wiki page in seconds, and the injector draws into what it renders
RENDER_TIMEOUT_MS: int = 60000

# Saves the page through the wiki's own edit form, as its Save button does, and returns the revision the page had
# before. Classic Wiki Pages have no REST API: the pages of the REST API are rich pages. A save answers with a redirect,
# which is not followed: it points to an address the wiki builds wrong for a request without a referrer.
SAVE_PAGE: str = """async ([wikiPath, content]) => {
    const html = await (await fetch(`/polarion/wiki/bin/edit/${wikiPath}`)).text();
    const form = [...new DOMParser().parseFromString(html, 'text/html').forms]
        .find(candidate => candidate.getAttribute('action').includes('/bin/save/'));
    const data = new FormData(form);
    const revision = data.get('revision');
    data.set('content', content);
    const response = await fetch(form.getAttribute('action'), {method: 'POST', body: data, redirect: 'manual'});
    return {revision, redirected: response.type === 'opaqueredirect'};
}"""


class PdfExporterWikiPageRevisionUiTest(ExportFormUiTestCase):
    """The button of a wiki page at an older revision, and the revision its export is of."""

    def test_wiki_page_at_an_older_revision_is_exported_at_that_revision(self) -> None:
        page: Page = self._open_page(f"/polarion/#/project/{self.project_id}/wiki/{quote(f'{SPACE}/{NAME}')}")
        try:
            wiki_path: str = f"project/{self.project_id}/page/{quote_plus(SPACE)}/{quote_plus(NAME)}"
            saved: dict[str, str | bool] = page.evaluate(SAVE_PAGE, [wiki_path, TEXT_OF_LATEST_REVISION])
            self.assertTrue(saved["redirected"], "the wiki did not save the page")
            older_revision: str = str(saved["revision"])

            wiki_page: Frame = self.ui_browser.find_frame(page, url_pattern="/polarion/wiki/bin/view/")
            # As a click on a revision in the history of the page does
            wiki_page.goto(urljoin(wiki_page.url, f"/polarion/wiki/bin/viewrev/{wiki_path}?pageTitle={quote_plus(NAME)}&rev={older_revision}&tab=history"))
            expect(wiki_page.locator(SHOW_CURRENT)).to_have_count(1, timeout=RENDER_TIMEOUT_MS)
            expect(wiki_page.get_by_text(TEXT_OF_OLDER_REVISION)).to_be_visible()

            wiki_page.locator(EXPORT_BUTTON_OF_WIKI_PAGE).click(timeout=RENDER_TIMEOUT_MS)
            export_button: Locator = page.get_by_role("button", name=EXPORT_BUTTON_OF_DIALOG, exact=True)
            expect(export_button).to_be_enabled()
            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual("WIKI_PAGE", export.params.get("documentType"))
        self.assertEqual(older_revision, export.params.get("revision"))
        text: str = pdf_text(export.file)
        self.assertIn(TEXT_OF_OLDER_REVISION, text)
        self.assertNotIn(TEXT_OF_LATEST_REVISION, text)
