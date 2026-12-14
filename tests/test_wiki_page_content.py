"""The text of an exported Classic Wiki Page, as its own Velocity reads it.

A page reads its own `{parameter:...}` lines through `$doc.getContent()`, because `$pageParameters` is empty
inside `{velocityV2}`. The page view gives `$doc` the page text. An export without a revision gave it a new,
empty document instead, so the page printed `false` (issue #1319).
"""

from __future__ import annotations

import io
from http import HTTPStatus

import pypdf
from python_sbb_polarion.extensions.pdf_exporter import DocumentType
from requests import Response

from tests.pdf_exporter_test_case import PdfExporterTestCase


LOCATION: str = "Specification/Page Content"


class PdfExporterWikiPageContentTest(PdfExporterTestCase):
    """Cases for `$doc.getContent()` in the export of a Classic Wiki Page."""

    def test_doc_gives_the_page_text_in_an_export_without_a_revision(self) -> None:
        response: Response = self._convert(
            project_id=self.project_id,
            location_path=LOCATION,
            custom_export_params={"documentType": DocumentType.WIKI_PAGE},
        )
        self.assertEqual(HTTPStatus.OK, response.status_code)
        reader: pypdf.PdfReader = pypdf.PdfReader(io.BytesIO(response.content))
        text: str = "\n".join(page.extract_text() for page in reader.pages)
        self.assertIn("Page text read: true", text)
