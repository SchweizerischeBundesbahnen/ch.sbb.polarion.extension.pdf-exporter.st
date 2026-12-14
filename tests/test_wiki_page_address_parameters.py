"""The parameters of the page address in the export of a Classic Wiki Page.

The page view reads them through `$request` and `{parameter:...}`. An export gave the page no request, so both
lost the values of the address, and a report printed its filters with their default values (issue #1317).
"""

from __future__ import annotations

import io
from http import HTTPStatus
from typing import TYPE_CHECKING

import pypdf
from python_sbb_polarion.extensions.pdf_exporter import DocumentType
from requests import Response

from tests.pdf_exporter_test_case import PdfExporterTestCase


if TYPE_CHECKING:
    from python_sbb_polarion.types import JsonDict


LOCATION: str = "Specification/Address Parameters"


class PdfExporterWikiPageAddressParametersTest(PdfExporterTestCase):
    """Cases for `urlQueryParameters` in the export of a Classic Wiki Page."""

    def test_a_parameter_of_the_address_reaches_the_page(self) -> None:
        text: str = self._exported_text({"color": "blue"})
        self.assertIn("Request: [blue]", text)
        self.assertIn("Parameter: [blue]", text)

    def test_without_parameters_the_page_shows_its_defaults(self) -> None:
        text: str = self._exported_text(None)
        self.assertIn("Request: []", text)
        self.assertIn("Parameter: [red]", text)

    def test_each_export_reads_its_own_parameters(self) -> None:
        # XWiki caches a rendered text by the query string, so a second value must not get the first one's text.
        self.assertIn("Request: [blue]", self._exported_text({"color": "blue"}))
        self.assertIn("Request: [green]", self._exported_text({"color": "green"}))

    def _exported_text(self, url_query_parameters: JsonDict | None) -> str:
        export_params: JsonDict = {"documentType": DocumentType.WIKI_PAGE}
        if url_query_parameters is not None:
            export_params["urlQueryParameters"] = url_query_parameters
        response: Response = self._convert(
            project_id=self.project_id,
            location_path=LOCATION,
            custom_export_params=export_params,
        )
        self.assertEqual(HTTPStatus.OK, response.status_code)
        reader: pypdf.PdfReader = pypdf.PdfReader(io.BytesIO(response.content))
        return "\n".join(page.extract_text() for page in reader.pages)
