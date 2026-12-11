"""The scope of a Velocity macro which a Classic Wiki Page defines, in exported documents.

One page defines `#pdfExporterStScopedMacro` inline, another page only calls it. Polarion gives each page view
a Velocity runtime of its own, so the call stays text when the user views the second page. An export must do
the same. Where it evaluates Velocity on the global runtime, the macro stays defined after the export of the
first page, and the export of the second page prints its body (issue #1318).
"""

from __future__ import annotations

import io
from http import HTTPStatus

import pypdf
from python_sbb_polarion.extensions.pdf_exporter import DocumentType
from requests import Response

from tests.pdf_exporter_test_case import PdfExporterTestCase


LIBRARY_LOCATION: str = "Specification/Velocity Macro Library"
USER_LOCATION: str = "Specification/Velocity Macro User"
MACRO_CALL: str = "#pdfExporterStScopedMacro()"
MACRO_BODY: str = "MACRO OF THE LIBRARY PAGE"


class PdfExporterVelocityMacroScopeTest(PdfExporterTestCase):
    """Cases for a macro defined by one Classic Wiki Page and called by another."""

    def test_macro_of_an_exported_page_is_not_defined_in_a_later_export(self) -> None:
        library_text: str = self._export_wiki_page_text(LIBRARY_LOCATION)
        self.assertIn("Library page", library_text)

        user_text: str = self._export_wiki_page_text(USER_LOCATION)
        self.assertNotIn(MACRO_BODY, user_text)
        self.assertIn(MACRO_CALL, user_text)

    def _export_wiki_page_text(self, location_path: str) -> str:
        response: Response = self._convert(
            project_id=self.project_id,
            location_path=location_path,
            custom_export_params={"documentType": DocumentType.WIKI_PAGE},
        )
        self.assertEqual(HTTPStatus.OK, response.status_code)
        reader: pypdf.PdfReader = pypdf.PdfReader(io.BytesIO(response.content))
        return "\n".join(page.extract_text() for page in reader.pages)
