"""Velocity 2, which the api-extender extension adds to Polarion, in exported documents.

A LiveDoc, a LiveReport and a Classic Wiki Page of the project template each hold the same `{velocityV2}`
regions. Each region uses syntax which Velocity v1.4 cannot parse: index access, map literals, block macros,
macro parameters with default values. An export which renders a region with Velocity v1.4 prints the markers
as text or turns the whole page into an error, so each case compares the exported pages with images.

The Classic Wiki Page also passes text to `$xwiki.parseContent`, which renders with Velocity v1.4 only. It
works where Velocity 2 evaluates the text first, and where the text holds a region of its own.
"""

from __future__ import annotations

from python_sbb_polarion.extensions.pdf_exporter import DocumentType

from tests import extension_support
from tests.pdf_exporter_test_case import PdfExporterTestCase


# The bundle the run installs for these cases, as TC_ADDITIONAL_BUNDLES names it
API_EXTENDER_BUNDLE: str = "ch.sbb.polarion.extension.api-extender"
LOCATION: str = "Specification/Velocity 2 Regions"


class PdfExporterVelocity2Test(PdfExporterTestCase):
    """Cases for the export of `{velocityV2}` regions, one per kind of document."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        extension_support.require(cls.create_extension_api("api-extender"), API_EXTENDER_BUNDLE)

    def test_live_doc(self) -> None:
        self._assert_convert_matches_snapshot(
            location_path=LOCATION,
            custom_prefix="test_velocity2_live_doc",
            expected_page_count=1,
        )

    def test_live_report(self) -> None:
        self._assert_convert_matches_snapshot(
            location_path=LOCATION,
            custom_prefix="test_velocity2_live_report",
            expected_page_count=1,
            custom_export_params={"documentType": DocumentType.LIVE_REPORT},
        )

    def test_wiki_page(self) -> None:
        self._assert_convert_matches_snapshot(
            location_path=LOCATION,
            custom_prefix="test_velocity2_wiki_page",
            expected_page_count=1,
            custom_export_params={"documentType": DocumentType.WIKI_PAGE},
        )
