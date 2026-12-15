"""The style rules of an exported Classic Wiki Page whose first output is a style element.

A `<style>` before any other output of the page applies in the page view. The export parsed the page as a whole
document, which moved the leading style into its head, and wrote back the body only: the rules were lost and the
text printed black (issue #1316).
"""

from __future__ import annotations

from http import HTTPStatus

from python_sbb_polarion.extensions.pdf_exporter import DocumentType
from requests import Response

from tests import pdf_probe
from tests.pdf_exporter_test_case import PdfExporterTestCase


LOCATION: str = "Specification/Leading Style"
RED: int = 0xFF0000
TEXT: str = "This text should be red."


class PdfExporterWikiPageLeadingStyleTest(PdfExporterTestCase):
    """Cases for a style element which comes before the content of a Classic Wiki Page."""

    def test_a_leading_style_element_applies(self) -> None:
        response: Response = self._convert(
            project_id=self.project_id,
            location_path=LOCATION,
            custom_export_params={"documentType": DocumentType.WIKI_PAGE},
        )
        self.assertEqual(HTTPStatus.OK, response.status_code)
        with pdf_probe.open_pdf(response.content) as document:
            colors: list[int] = [span.color for page in document for span in pdf_probe.spans(page) if TEXT in span.text]
        self.assertEqual([RED], colors)
