from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

from tests.collection_test_case import pdf_text
from tests.export_form_ui_test_case import IDS_OF_DIALOG, IDS_OF_PANEL, ExportFormUiTestCase
from tests.modules_collection_test_case import DESCRIPTION_AT_HEAD, DESCRIPTION_IN_COLLECTION, MODULE_A, ModulesCollectionTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Page

    from tests.export_form_ui_test_case import Export


class PdfExporterRevisionUiTest(ExportFormUiTestCase, ModulesCollectionTestCase):
    """The export form exports a document opened in the past as the page shows it, and not as it is now.

    Polarion shows a document in the past in two ways: at a revision, which the address names as a
    parameter, and in a baseline, which the address names in its path. The form reads each there and
    sends it with the export, as it does with a collection. A form which leaves it out exports the
    latest revision without an error, and a test of the REST API, which names the revision itself,
    cannot tell.

    The work item of the document is changed after the revision the collection of these tests was made
    at, so that revision is one at which the document reads differently from now.
    """

    def test_dialog_exports_the_document_at_the_revision_it_is_opened_at(self) -> None:
        self._check_revision_is_exported(IDS_OF_DIALOG)

    def test_document_properties_panel_exports_the_document_at_the_revision_it_is_opened_at(self) -> None:
        self._check_revision_is_exported(IDS_OF_PANEL)

    def test_dialog_exports_the_document_as_the_baseline_holds_it(self) -> None:
        self._check_baseline_is_exported(IDS_OF_DIALOG)

    def test_document_properties_panel_exports_the_document_as_the_baseline_holds_it(self) -> None:
        self._check_baseline_is_exported(IDS_OF_PANEL)

    def test_dialog_exports_the_document_as_it_is_now_where_the_address_names_no_revision(self) -> None:
        export: Export = self._export(self._document_path(quote(MODULE_A)), IDS_OF_DIALOG)

        self.assertNotIn("revision", export.params)
        self.assertNotIn("baselineRevision", export.params)
        self.assertIn(DESCRIPTION_AT_HEAD, pdf_text(export.file))

    def _check_revision_is_exported(self, ids: str) -> None:
        export: Export = self._export(f"{self._document_path(quote(MODULE_A))}?revision={self.collection_revision}", ids)

        self.assertEqual(self.collection_revision, export.params.get("revision"))
        self.assertNotIn("baselineRevision", export.params)
        self._assert_reads_as_in_the_past(export)

    def _check_baseline_is_exported(self, ids: str) -> None:
        export: Export = self._export(f"/polarion/#/baseline/{self.collection_revision}/project/{self.project_id}/wiki/{quote(MODULE_A)}", ids)

        self.assertEqual(self.collection_revision, export.params.get("baselineRevision"))
        self.assertNotIn("revision", export.params)
        self._assert_reads_as_in_the_past(export)

    def _assert_reads_as_in_the_past(self, export: Export) -> None:
        text: str = pdf_text(export.file)
        self.assertIn(DESCRIPTION_IN_COLLECTION, text)
        self.assertNotIn(DESCRIPTION_AT_HEAD, text)

    def _export(self, path: str, ids: str) -> Export:
        page: Page = self.ui_browser.open_page(path)
        try:
            return self._export_through(page, self._show(page, ids).click)
        finally:
            page.close()
