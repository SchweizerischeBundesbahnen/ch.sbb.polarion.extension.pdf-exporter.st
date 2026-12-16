from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from tests.status_changed_document_test_case import MATCHING_QUERY, PACKAGE, StatusChangedDocumentTestCase


if TYPE_CHECKING:
    from requests import Response


class PdfExporterStylePackageAtRevisionTest(StatusChangedDocumentTestCase):
    """A style package is offered for a document as the document is at the revision it is opened at.

    Until 14.1.1 the matching query of a style package ran against the latest revision only, so a
    document opened in the past, or from a collection which holds it at a past revision, was offered
    the style packages of what it is now.
    """

    def setUp(self) -> None:
        super().setUp()
        saved: Response = self.api().save_style_package(PACKAGE, {"matchingQuery": MATCHING_QUERY}, self.scope)
        self._assert_status(HTTPStatus.NO_CONTENT, saved)
        self.addCleanup(self.api().delete_style_package, PACKAGE, self.scope)

    def test_style_package_is_offered_for_the_document_as_it_is_now(self) -> None:
        self._wait_until_offered(None)

    def test_style_package_is_offered_for_the_document_at_a_revision_it_matches_at(self) -> None:
        self._wait_until_offered(self.active_revision)

    def test_style_package_is_not_offered_for_the_document_at_a_revision_it_does_not_match_at(self) -> None:
        # Not before the index answers for a later revision, or an index which has not caught up would pass the test
        self._wait_until_offered(self.active_revision)

        self.assertNotIn(PACKAGE, self._offered(self.draft_revision))

    def test_style_package_is_not_offered_for_the_document_opened_from_a_collection_which_holds_it_at_a_revision_it_does_not_match_at(self) -> None:
        # Not before the index answers for a later revision, or an index which has not caught up would pass the test
        self._wait_until_offered(self.active_revision)

        collection_id: str = self._collection_holding_the_draft()

        self.assertNotIn(PACKAGE, self._offered(None, collection_id))
