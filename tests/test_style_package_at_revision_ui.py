from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

from playwright.sync_api import expect

from tests.export_form_ui_test_case import IDS_OF_DIALOG, IDS_OF_PANEL, STYLE_PACKAGE, ExportFormUiTestCase
from tests.status_changed_document_test_case import DOCUMENT, MATCHING_QUERY, PACKAGE, StatusChangedDocumentTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page


class PdfExporterStylePackageAtRevisionUiTest(ExportFormUiTestCase, StatusChangedDocumentTestCase):
    """The export form offers the style packages of a document as the document is at the revision it is opened at.

    The form reads the revision from the address of the page and names it when it asks for the style
    packages. A form which leaves it out is offered those of the latest revision without an error, and a
    test of the REST API, which names the revision itself, cannot tell.
    """

    def setUp(self) -> None:
        super().setUp()
        self._create_style_package(PACKAGE, {"matchingQuery": MATCHING_QUERY})
        # Not before the index answers for the revision the document is active at, or an index which has not caught up would pass the tests
        self._wait_until_offered(self.active_revision)

    def test_dialog_does_not_offer_a_style_package_the_document_does_not_match_at_the_revision_it_is_opened_at(self) -> None:
        self._check_not_offered_at_draft_revision(IDS_OF_DIALOG)

    def test_document_properties_panel_does_not_offer_a_style_package_the_document_does_not_match_at_the_revision_it_is_opened_at(self) -> None:
        self._check_not_offered_at_draft_revision(IDS_OF_PANEL)

    def test_dialog_does_not_offer_a_style_package_the_document_does_not_match_at_the_revision_a_collection_holds_it_at(self) -> None:
        self._check_not_offered_in_collection_holding_the_draft(IDS_OF_DIALOG)

    def test_document_properties_panel_does_not_offer_a_style_package_the_document_does_not_match_at_the_revision_a_collection_holds_it_at(self) -> None:
        self._check_not_offered_in_collection_holding_the_draft(IDS_OF_PANEL)

    def test_dialog_offers_a_style_package_the_document_matches_where_the_address_names_no_revision(self) -> None:
        page: Page = self._open_page(self._document_path(quote(DOCUMENT)))
        try:
            expect(self._options_of_style_package(page, IDS_OF_DIALOG).filter(has_text=PACKAGE)).to_have_count(1)
        finally:
            page.close()

    def _check_not_offered_at_draft_revision(self, ids: str) -> None:
        page: Page = self._open_page(f"{self._document_path(quote(DOCUMENT))}?revision={self.draft_revision}")
        try:
            expect(self._options_of_style_package(page, ids).filter(has_text=PACKAGE)).to_have_count(0)
        finally:
            page.close()

    def _check_not_offered_in_collection_holding_the_draft(self, ids: str) -> None:
        # The address names the collection and no revision: the form has to name the collection for the server to find the revision
        collection_id: str = self._collection_holding_the_draft()
        page: Page = self._open_page(f"/polarion/#/project/{quote(self.project_id)}/collection/{quote(collection_id)}/wiki/{quote(DOCUMENT)}")
        try:
            expect(self._options_of_style_package(page, ids).filter(has_text=PACKAGE)).to_have_count(0)
        finally:
            page.close()

    def _options_of_style_package(self, page: Page, ids: str) -> Locator:
        """Show the form, open its list of style packages and return the options in it."""
        self._show(page, ids)
        self._form(page, ids).get_by_role("combobox", name=STYLE_PACKAGE, exact=True).click()
        options: Locator = page.get_by_role("option")
        # The list is open once it shows an option: a count before that is no count of the list
        expect(options.first).to_be_visible()
        return options
