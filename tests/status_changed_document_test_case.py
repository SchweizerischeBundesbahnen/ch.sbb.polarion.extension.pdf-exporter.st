from __future__ import annotations

import time
from http import HTTPStatus
from typing import TYPE_CHECKING, ClassVar

from python_sbb_polarion.types import MediaType

from tests.collection_test_case import CollectionTestCase


if TYPE_CHECKING:
    from python_sbb_polarion.types import JsonDict, JsonList
    from requests import Response


SPACE: str = "Testing"
DOCUMENT_NAME: str = "Style Package at Revision"
DOCUMENT: str = f"{SPACE}/{DOCUMENT_NAME}"
# The workflow of the documents of the project moves a draft to active with this action, and only once it has a version
MARK_ACTIVE: str = "mark_active"
# A style package which matches the document once it is active, and not while it is a draft
MATCHING_QUERY: str = "NOT status:draft"
PACKAGE: str = "Not a Draft"
# Polarion indexes a change some seconds after its commit, and answers a query from the index
INDEX_POLL_INTERVAL_SECONDS: float = 2.0
INDEX_POLL_MAX_ATTEMPTS: int = 60


class StatusChangedDocumentTestCase(CollectionTestCase):
    """A document which was a draft at one revision and is active from a later one.

    A style package is offered for a document by a query, which Polarion runs against its fields. The
    status is a field which changes from revision to revision, so the document answers the query of
    MATCHING_QUERY at one revision and not at the other.

    The status can be moved forward once only, so the document is made once for the run and every test
    class which needs it finds it here, whichever of them runs first.
    """

    draft_revision: ClassVar[str | None] = None
    active_revision: ClassVar[str]

    def setUp(self) -> None:
        super().setUp()
        if StatusChangedDocumentTestCase.draft_revision is None:
            self._create_document_and_mark_it_active()

    def _create_document_and_mark_it_active(self) -> None:
        document: JsonDict = {
            "type": "documents",
            "attributes": {
                "moduleName": DOCUMENT_NAME,
                "title": DOCUMENT_NAME,
                # A document created through the REST API has no status of its own, and the workflow moves none
                "type": "generic",
                "status": "draft",
                "homePageContent": {"type": MediaType.HTML, "value": "<p>Draft first, active later</p>"},
            },
        }
        self._assert_status(HTTPStatus.CREATED, self.polarion_api().create_documents(self.project_id, SPACE, {"data": [document]}))
        draft_revision: str = self._latest_revision()

        changed: JsonDict = {"type": "documents", "id": f"{self.project_id}/{DOCUMENT}", "attributes": {"version": "1.0"}}
        self._assert_status(HTTPStatus.NO_CONTENT, self.polarion_api().update_document(self.project_id, SPACE, DOCUMENT_NAME, {"data": changed}, workflow_action=MARK_ACTIVE))
        StatusChangedDocumentTestCase.active_revision = self._latest_revision()
        # Not before everything is in place: a test which finds the revision takes the rest as given
        StatusChangedDocumentTestCase.draft_revision = draft_revision

    def _wait_until_offered(self, revision: str | None) -> None:
        """Wait until PACKAGE is offered for the document at the revision, HEAD where it is None, and fail where it never is."""
        offered: list[str] = []
        for _ in range(INDEX_POLL_MAX_ATTEMPTS):
            offered = self._offered(revision)
            if PACKAGE in offered:
                return
            time.sleep(INDEX_POLL_INTERVAL_SECONDS)
        self.fail(f"{PACKAGE} is not offered at revision {revision or 'HEAD'}, only {offered}")

    def _collection_holding_the_draft(self) -> str:
        """Create a collection which holds the document at the revision it is a draft at, and wait until Polarion reads it.

        Until then Polarion resolves the document to its latest revision, at which PACKAGE is offered.
        The caller checks the result: a wait which runs out leaves PACKAGE offered.
        """
        collection_id: str = self._create_collection(((SPACE, DOCUMENT_NAME, self.draft_revision),))
        self._wait_until_polarion_reads_the_collection(lambda: PACKAGE not in self._offered(None, collection_id))
        return collection_id

    def _offered(self, revision: str | None, collection: str | None = None) -> list[str]:
        identifier: JsonDict = {"projectId": self.project_id, "spaceId": SPACE, "documentName": DOCUMENT_NAME}
        if revision is not None:
            identifier["revision"] = revision
        if collection is not None:
            identifier["collection"] = collection
        data: JsonList = [identifier]
        response: Response = self.api().find_suitable_style_package_names(data=data)
        self._assert_status(HTTPStatus.OK, response)
        return [entry["name"] for entry in response.json()]
