from __future__ import annotations

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, cast

from playwright.sync_api import expect

from tests.admin_ui_test_case import AdminUiTestCase
from tests.constants import PdfExporterFeature


if TYPE_CHECKING:
    from playwright.sync_api import Download, Frame, Locator, Page
    from python_sbb_polarion.types import JsonDict


ROWS: str = ".translations-table tbody tr"
ADD: str = "Add a translation"
EXPORT: str = "Export"
ENGLISH: str = "English translation"
GERMAN: str = "German translation"
FRENCH: str = "French translation"
ITALIAN: str = "Italian translation"
SAVED: JsonDict = {
    "translations": {
        "Saved first": [{"language": "de", "value": "Erstes"}, {"language": "fr", "value": "Premier"}, {"language": "it", "value": "Primo"}],
        "Saved second": [{"language": "de", "value": "Zweites"}, {"language": "fr", "value": "Deuxième"}, {"language": "it", "value": "Secondo"}],
    }
}
GERMAN_TYPED: str = "Getippt"


class PdfExporterAdminLocalizationUiTest(AdminUiTestCase):
    """The Localization page: a table of English texts and what each is in German, French and Italian."""

    def test_localization_page_shows_the_translations_which_are_saved(self) -> None:
        self._save_setting(PdfExporterFeature.LOCALIZATION, SAVED)

        page: Page = self._open_admin_page("localization")
        try:
            app: Frame = self._app(page, "localization")
            rows: Locator = app.locator(ROWS)

            expect(rows).to_have_count(2)
            self.assertEqual(["Saved first", "Erstes", "Premier", "Primo"], self._cells(rows.nth(0)))
            self.assertEqual(["Saved second", "Zweites", "Deuxième", "Secondo"], self._cells(rows.nth(1)))
        finally:
            page.close()

    def test_localization_page_saves_a_translation_typed_and_one_added(self) -> None:
        self._save_setting(PdfExporterFeature.LOCALIZATION, SAVED)

        page: Page = self._open_admin_page("localization")
        try:
            app: Frame = self._app(page, "localization")
            rows: Locator = app.locator(ROWS)
            # Not before the setting is read: it would replace what was typed
            expect(rows).to_have_count(2)
            rows.nth(0).get_by_label(GERMAN).fill(GERMAN_TYPED)

            app.get_by_title(ADD).click()
            added: Locator = rows.nth(2)
            added.get_by_label(ENGLISH).fill("Added")
            added.get_by_label(GERMAN).fill("Hinzugefügt")
            added.get_by_label(FRENCH).fill("Ajouté")
            added.get_by_label(ITALIAN).fill("Aggiunto")

            self._save(app)
        finally:
            page.close()

        translations: dict[str, list[JsonDict]] = self._translations()
        self.assertEqual({"Saved first", "Saved second", "Added"}, set(translations))
        self.assertEqual({"de": GERMAN_TYPED, "fr": "Premier", "it": "Primo"}, self._by_language(translations["Saved first"]))
        self.assertEqual({"de": "Hinzugefügt", "fr": "Ajouté", "it": "Aggiunto"}, self._by_language(translations["Added"]))

    def test_localization_page_saves_without_a_translation_deleted(self) -> None:
        self._save_setting(PdfExporterFeature.LOCALIZATION, SAVED)

        page: Page = self._open_admin_page("localization")
        try:
            app: Frame = self._app(page, "localization")
            rows: Locator = app.locator(ROWS)
            expect(rows).to_have_count(2)

            app.get_by_role("button", name="Delete translation of Saved first", exact=True).click()
            expect(rows).to_have_count(1)

            self._save(app)
        finally:
            page.close()

        self.assertEqual({"Saved second"}, set(self._translations()))

    def test_localization_page_exports_the_translations_of_a_language(self) -> None:
        self._save_setting(PdfExporterFeature.LOCALIZATION, SAVED)

        page: Page = self._open_admin_page("localization")
        try:
            app: Frame = self._app(page, "localization")
            expect(app.locator(ROWS)).to_have_count(2)

            with page.expect_download() as download_info:
                # The first of the three is under the German translations
                app.get_by_role("button", name=EXPORT, exact=True).first.click()
            download: Download = download_info.value
            with tempfile.TemporaryDirectory() as folder:
                # The browser is not on this machine, so the file is brought here to be read
                file: Path = Path(folder) / download.suggested_filename
                download.save_as(file)
                exported: str = file.read_text(encoding="utf-8")
        finally:
            page.close()

        self.assertTrue(download.suggested_filename.endswith(".xlf"), download.suggested_filename)
        self.assertIn("Erstes", exported)
        self.assertIn("Zweites", exported)
        # The file is of one language
        self.assertNotIn("Premier", exported)

    @staticmethod
    def _cells(row: Locator) -> list[str]:
        return [row.get_by_label(column).input_value() for column in (ENGLISH, GERMAN, FRENCH, ITALIAN)]

    def _translations(self) -> dict[str, list[JsonDict]]:
        """The translations of the project, by the English text each is of."""
        return cast("dict[str, list[JsonDict]]", self._setting(PdfExporterFeature.LOCALIZATION)["translations"])

    @staticmethod
    def _by_language(translations: list[JsonDict]) -> dict[str, str]:
        return {str(translation["language"]): str(translation["value"]) for translation in translations}
