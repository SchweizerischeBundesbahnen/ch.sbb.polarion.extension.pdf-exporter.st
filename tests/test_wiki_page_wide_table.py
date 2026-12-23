"""A table of an exported Classic Wiki Page which is too wide for the page.

The export gives the long words of such a table places to break, and shorter parts as long as the table does not fit.
No line may break before a comma, so a word, the spaces after it and the comma count as one word. With many spaces the
first pass broke that word among the spaces, and the next one cut it at the very same place: the export failed with
HTTP 500 (issue #1351).
"""

from __future__ import annotations

from http import HTTPStatus

from python_sbb_polarion.extensions.pdf_exporter import DocumentType
from requests import Response

from tests import pdf_probe
from tests.pdf_exporter_test_case import PdfExporterTestCase


LOCATION: str = "Specification/Wide Table"
# The text of the cell without its spaces: the export breaks its words over several lines
TEXT_OF_THE_CELL: str = "Maintenance,Safety"


class PdfExporterWikiPageWideTableTest(PdfExporterTestCase):
    """Cases for the long words of a table which leaves its columns no room."""

    def test_many_spaces_before_a_comma_are_exported(self) -> None:
        response: Response = self._convert(
            project_id=self.project_id,
            location_path=LOCATION,
            custom_export_params={"documentType": DocumentType.WIKI_PAGE},
        )
        self.assertEqual(HTTPStatus.OK, response.status_code)
        with pdf_probe.open_pdf(response.content) as document:
            text: str = "".join(pdf_probe.text(page) for page in document)
        self.assertIn(TEXT_OF_THE_CELL, "".join(text.split()))
