"""The pages which a Classic Wiki Page names without their project, in its export.

`$xwiki.getDocument("Space.Page")` and `("Space/Page")` look for the page in the project of the page which is shown.
The export did not tell Polarion this project, so both gave an empty page, without an error (issue #1350).
"""

from __future__ import annotations

from http import HTTPStatus

from python_sbb_polarion.extensions.pdf_exporter import DocumentType
from requests import Response

from tests import pdf_probe
from tests.pdf_exporter_test_case import PdfExporterTestCase


LOCATION: str = "Specification/Page Names"
TEXT_OF_THE_NAMED_PAGE: str = "Text of the named page"


class PdfExporterWikiPageNamesTest(PdfExporterTestCase):
    """Cases for `$xwiki.getDocument()` in the export of a Classic Wiki Page."""

    def test_a_page_named_without_its_project_is_found(self) -> None:
        response: Response = self._convert(
            project_id=self.project_id,
            location_path=LOCATION,
            custom_export_params={"documentType": DocumentType.WIKI_PAGE},
        )
        self.assertEqual(HTTPStatus.OK, response.status_code)
        with pdf_probe.open_pdf(response.content) as document:
            text: str = "\n".join(pdf_probe.text(page) for page in document)
        for name in ("By a dot", "By a slash"):
            with self.subTest(name=name):
                self.assertIn(f"{name}: [{TEXT_OF_THE_NAMED_PAGE}]", text)
