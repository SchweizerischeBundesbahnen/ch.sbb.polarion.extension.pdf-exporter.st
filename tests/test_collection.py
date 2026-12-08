from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, ClassVar

from python_sbb_polarion.extensions.pdf_exporter import DocumentType
from python_sbb_polarion.types import MediaType

from tests.collection_test_case import CollectionTestCase


if TYPE_CHECKING:
    from python_sbb_polarion.core import PolarionApiV1
    from python_sbb_polarion.types import JsonDict
    from requests import Response


SPACE: str = "Testing"
DOCUMENT_NAME: str = "Collection Export"
TEXT_IN_COLLECTION: str = "The text the collection holds"
TEXT_AT_HEAD: str = "The text written after the collection was closed"
UNKNOWN_COLLECTION: str = "999999"
# Two tests each expect the pages of one state of the document, so they share its images
PAGES_AT_HEAD: str = "test_collection_document_at_head"
PAGES_IN_COLLECTION: str = "test_collection_document_in_collection"


class PdfExporterCollectionTest(CollectionTestCase):
    """A document opened from a collection is exported as the collection shows it.

    A closed collection holds each of its documents at a revision. The document of these tests is
    changed after the collection was closed, so its two states tell an export which read the
    collection from one which read the latest revision, which is what the exporter did before it
    knew of collections.
    """

    collection_id: ClassVar[str | None] = None

    def setUp(self) -> None:
        super().setUp()
        if self.__class__.collection_id is None:
            self._close_collection_and_change_document()

    def test_document_is_exported_at_head_without_collection(self) -> None:
        self._assert_convert_matches_snapshot(location_path=self._location(), custom_prefix=PAGES_AT_HEAD, expected_page_count=1)

    def test_document_is_exported_as_the_collection_holds_it(self) -> None:
        self._assert_convert_matches_snapshot(location_path=self._location(), custom_prefix=PAGES_IN_COLLECTION, expected_page_count=1, custom_export_params={"collection": self.collection_id})

    def test_collection_named_with_its_project_is_read_as_well(self) -> None:
        # The address of a collection of another project names it this way
        custom_export_params: JsonDict = {"collection": f"{self.project_id}/{self.collection_id}"}
        self._assert_convert_matches_snapshot(location_path=self._location(), custom_prefix=PAGES_IN_COLLECTION, expected_page_count=1, custom_export_params=custom_export_params)

    def test_revision_of_the_request_wins_over_the_collection(self) -> None:
        custom_export_params: JsonDict = {"collection": self.collection_id, "revision": self._latest_revision()}
        self._assert_convert_matches_snapshot(location_path=self._location(), custom_prefix=PAGES_AT_HEAD, expected_page_count=1, custom_export_params=custom_export_params)

    def test_filename_is_generated_for_a_document_of_a_collection(self) -> None:
        data: JsonDict = {
            "projectId": self.project_id,
            "locationPath": self._location(),
            "documentType": DocumentType.LIVE_DOC,
        }

        outside_of_collection: Response = self.api().generate_document_export_filename(data=data)
        in_collection: Response = self.api().generate_document_export_filename(data={**data, "collection": self.collection_id})

        self.assertEqual(HTTPStatus.OK, in_collection.status_code)
        self.assertIn(DOCUMENT_NAME, in_collection.text)
        self.assertEqual(outside_of_collection.text, in_collection.text)

    def test_collection_which_does_not_exist_is_refused(self) -> None:
        # Exporting the latest revision instead would hand out the wrong document, and it would not look wrong
        response: Response = self._convert(project_id=self.project_id, location_path=self._location(), custom_export_params={"collection": UNKNOWN_COLLECTION}, print_error=False)

        self.assertEqual(HTTPStatus.BAD_REQUEST, response.status_code)
        self.assertIn(UNKNOWN_COLLECTION, response.text)

    def _close_collection_and_change_document(self) -> None:
        polarion_api: PolarionApiV1 = self.polarion_api()
        document: JsonDict = {"type": "documents", "attributes": {"moduleName": DOCUMENT_NAME, "title": DOCUMENT_NAME, "homePageContent": home_page_content(TEXT_IN_COLLECTION)}}
        self._assert_status(HTTPStatus.CREATED, polarion_api.create_documents(self.project_id, SPACE, {"data": [document]}))

        # Polarion closes a collection only when each of its documents is held at a revision
        collection_id: str = self._create_collection(((SPACE, DOCUMENT_NAME, self._latest_revision()),))
        self._assert_status(HTTPStatus.NO_CONTENT, polarion_api.close_collection(self.project_id, collection_id))

        changed: JsonDict = {"type": "documents", "id": f"{self.project_id}/{SPACE}/{DOCUMENT_NAME}", "attributes": {"homePageContent": home_page_content(TEXT_AT_HEAD)}}
        self._assert_status(HTTPStatus.NO_CONTENT, polarion_api.update_document(self.project_id, SPACE, DOCUMENT_NAME, {"data": changed}))

        self._wait_until_polarion_reads_the_collection(lambda: TEXT_IN_COLLECTION in self._export_text(self._location(), {"collection": collection_id}))
        # Not before everything is in place: a test which finds the collection takes the rest as given
        self.__class__.collection_id = collection_id

    def _location(self) -> str:
        return f"{SPACE}/{DOCUMENT_NAME}"


def home_page_content(text: str) -> JsonDict:
    return {"type": MediaType.HTML, "value": f"<h1>Collection export</h1><p>{text}</p>"}
