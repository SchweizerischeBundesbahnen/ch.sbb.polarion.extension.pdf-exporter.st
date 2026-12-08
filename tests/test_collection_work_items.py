from __future__ import annotations

from tests.collection_test_case import pdf_text
from tests.modules_collection_test_case import (
    LINKS_AT_HEAD,
    LINKS_IN_COLLECTION,
    MODULE_A,
    MODULE_C,
    PAGES_AT_HEAD,
    PAGES_IN_COLLECTION,
    TITLE_AT_HEAD,
    TITLE_IN_COLLECTION,
    WORK_ITEM_OF_MODULE_A,
    WORK_ITEM_OF_MODULE_B,
    ModulesCollectionTestCase,
)


class PdfExporterCollectionWorkItemsTest(ModulesCollectionTestCase):
    """The work items of a document opened from a collection are exported at the revisions the collection shows them at."""

    def test_work_item_is_exported_at_head_without_collection(self) -> None:
        self._assert_convert_matches_snapshot(location_path=MODULE_A, custom_prefix=PAGES_AT_HEAD, expected_page_count=1)

    def test_work_item_is_exported_at_the_revision_the_collection_holds_its_document_at(self) -> None:
        self._assert_convert_matches_snapshot(location_path=MODULE_A, custom_prefix=PAGES_IN_COLLECTION, expected_page_count=1, custom_export_params={"collection": self.collection_id})

    def test_linked_work_items_are_exported_at_head_without_collection(self) -> None:
        pdf: bytes = self._export_pdf(MODULE_C)
        text: str = pdf_text(pdf)

        self.assertIn(WORK_ITEM_OF_MODULE_A, text)
        self.assertIn(TITLE_AT_HEAD, text)
        self.assertIn(WORK_ITEM_OF_MODULE_B, text)
        self.assertNotIn(f": {self.collection_revision}", text)
        self._assert_pdf_matches_snapshot(pdf, LINKS_AT_HEAD, expected_page_count=1)

    def test_linked_work_item_is_exported_at_the_revision_the_collection_holds_it_at(self) -> None:
        pdf: bytes = self._export_pdf(MODULE_C, {"collection": self.collection_id})
        text: str = pdf_text(pdf)

        self.assertIn(WORK_ITEM_OF_MODULE_A, text)
        self.assertIn(TITLE_IN_COLLECTION, text)
        self.assertIn(f": {self.collection_revision}", text)
        self.assertNotIn(TITLE_AT_HEAD, text)
        # The revision is a number of the server, so the text is what tells it and the image leaves it out
        self._assert_pdf_matches_snapshot(pdf, LINKS_IN_COLLECTION, expected_page_count=1, text_of_the_server=self.collection_revision)

    def test_linked_work_item_outside_of_the_collection_is_not_exported(self) -> None:
        # Polarion shows no link which leads out of the collection, so the export of it has none
        text: str = self._export_text(MODULE_C, {"collection": self.collection_id})

        self.assertNotIn(WORK_ITEM_OF_MODULE_B, text)
