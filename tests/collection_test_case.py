from __future__ import annotations

import time
from http import HTTPStatus
from typing import TYPE_CHECKING

from tests import pdf_probe
from tests.constants import PDF_RENDER_DPI
from tests.pdf_exporter_test_case import PdfExporterTestCase


if TYPE_CHECKING:
    from collections.abc import Callable

    from python_sbb_polarion.types import JsonDict, JsonValue
    from requests import Response


COLLECTION_POLL_INTERVAL_SECONDS: float = 2.0
COLLECTION_POLL_MAX_ATTEMPTS: int = 60
POINTS_PER_INCH: int = 72


class CollectionTestCase(PdfExporterTestCase):
    """What the tests of an export from a collection share: a collection made for them, and the text of an export."""

    def _latest_revision(self) -> str:
        """Read the revision the project is at.

        A document read without a revision carries none, and Polarion lists a revision only minutes
        after its commit, so the revision is taken from a baseline of the project created right now.
        """
        response: Response = self.__class__.elibrary.test_data_api.create_baseline(self.project_id, f"Baseline {time.time_ns()}")
        self._assert_status(HTTPStatus.CREATED, response)
        revision: str = response.json()["revision"]
        return revision

    def _create_collection(self, documents: tuple[tuple[str, str, str | None], ...]) -> str:
        """Create a collection of the documents, each given as its space, its name and the revision it is held at.

        A document without a revision is held at its latest one, and Polarion does not close a collection which has such a document.
        """
        elements: list[JsonValue] = []
        for space, name, revision in documents:
            element: JsonDict = {"type": "documents", "id": f"{self.project_id}/{space}/{name}"}
            if revision is not None:
                element["revision"] = revision
            elements.append(element)
        collection: JsonDict = {"type": "collections", "attributes": {"name": f"Collection {time.time_ns()}"}, "relationships": {"documents": {"data": elements}}}
        created: Response = self.polarion_api().create_collections(self.project_id, {"data": [collection]})
        self._assert_status(HTTPStatus.CREATED, created)
        collection_id: str = created.json()["data"][0]["id"].split("/")[-1]
        return collection_id

    def _wait_until_polarion_reads_the_collection(self, reads_the_collection: Callable[[], bool]) -> None:
        """Wait until Polarion resolves a document to the revision the new collection holds it at.

        It does so only some time after the collection was saved, up to 20 seconds on a local server,
        and resolves the document to its latest revision until then. A wait which runs out is left to
        the tests to report: they fail on what the latest revision shows.
        """
        for _ in range(COLLECTION_POLL_MAX_ATTEMPTS):
            if reads_the_collection():
                return
            time.sleep(COLLECTION_POLL_INTERVAL_SECONDS)

    def _assert_status(self, expected: HTTPStatus, response: Response) -> None:
        # The answer of Polarion says what it refused, which the status alone does not
        self.assertEqual(expected, response.status_code, response.text)

    def _export_text(self, location_path: str, export_params: JsonDict | None = None) -> str:
        response: Response = self._convert(project_id=self.project_id, location_path=location_path, custom_export_params=export_params)
        self._assert_status(HTTPStatus.OK, response)
        return pdf_text(response.content)

    def _export_pdf(self, location_path: str, export_params: JsonDict | None = None) -> bytes:
        """Export with a header and a footer which do not print the time of the export, as a snapshot needs it."""
        previous_header_footer_settings: JsonDict
        previous_header_footer_settings, _ = self._save_header_footer_settings(self.HEADER_FOOTER_WITHOUT_TIMESTAMP)
        try:
            response: Response = self._convert(project_id=self.project_id, location_path=location_path, custom_export_params=export_params)
        finally:
            self._save_header_footer_settings(previous_header_footer_settings)
        self._assert_status(HTTPStatus.OK, response)
        return response.content

    def _assert_pdf_matches_snapshot(self, pdf: bytes, custom_prefix: str, expected_page_count: int, text_of_the_server: str | None = None) -> None:
        """Compare the pages of a PDF with the stored snapshot.

        Args:
            pdf: The PDF
            custom_prefix: What the images of the snapshot are named with
            expected_page_count: How many pages the PDF has to have
            text_of_the_server: A text which differs from server to server, such as a revision. It is left out of the comparison
        """
        page_numbers: int = self._pdf_to_png(pdf_bytes=pdf, custom_prefix=custom_prefix, output_folder=self._get_output_folder())
        self.assertEqual(expected_page_count, page_numbers)
        self._compare_pdf_pages(
            custom_prefix=custom_prefix,
            page_numbers=page_numbers,
            expected_folder=self._get_expected_folder(),
            output_folder=self._get_output_folder(),
            ignore_regions_per_page=regions_of_text(pdf, text_of_the_server) if text_of_the_server else None,
        )


def pdf_text(pdf: bytes) -> str:
    """The text of all pages of a PDF, on one line, so a text which wraps is still found."""
    with pdf_probe.open_pdf(pdf) as document:
        return " ".join(" ".join(pdf_probe.text(page) for page in document).split())


def regions_of_text(pdf: bytes, text: str) -> dict[int, list[tuple[int, int, int, int]]]:
    """Where a text is on the pages of a PDF, in the pixels its pages are rendered to, for each page which has it.

    A region runs to the right edge of the page: the text may be longer on another server, and it is the last of its line.
    The text is looked for word by word, and a word of the page which only has a word of the text in it counts as well,
    as one in brackets does.
    """
    scale: float = PDF_RENDER_DPI / POINTS_PER_INCH
    searched: list[str] = text.split()
    regions: dict[int, list[tuple[int, int, int, int]]] = {}
    with pdf_probe.open_pdf(pdf) as document:
        for page_number, page in enumerate(document, start=1):
            right_edge: int = int(pdf_probe.size(page)[0] * scale)
            words: list[pdf_probe.Word] = pdf_probe.words(page)
            found: list[tuple[int, int, int, int]] = [
                (int(word.box.x0 * scale), int(word.box.y0 * scale), right_edge, int(word.box.y1 * scale) + 1)
                for start in range(len(words) - len(searched) + 1)
                if all(part in words[start + offset].text for offset, part in enumerate(searched))
                for word in words[start : start + len(searched)]
            ]
            if found:
                regions[page_number] = found
    return regions
