from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, cast

from playwright.sync_api import expect

from tests.admin_ui_test_case import DEFAULT, AdminUiTestCase
from tests.constants import PdfExporterFeature


if TYPE_CHECKING:
    from playwright.sync_api import Frame, Locator, Page
    from python_sbb_polarion.types import JsonDict, JsonValue
    from requests import Response


SELECTED: str = "Selected style package:"
ADD_NEW: str = "Add new style package"
NAME_OF_NEW: str = "New style package name:"
SAVE_NAME: str = "Save"
WEIGHT: str = "#style-package-weight"
WATERMARK: str = "#watermark"
PAPER_SIZE: str = "Paper size:"
ORIENTATION: str = "Orientation:"
ADDED: str = "Added in a browser"
HEAVIER: str = "Heavier"
LIGHTER: str = "Lighter"
NAMES_BY_WEIGHT: str = ".weights-list .name"


class PdfExporterAdminStylePackageUiTest(AdminUiTestCase):
    """The Style Package page, which edits what a style package sets, and the Style Package Weights one, which orders them."""

    def test_style_package_page_shows_the_style_package_which_is_saved(self) -> None:
        self._save_style_package(DEFAULT, weight=35, paperSize="A3", orientation="LANDSCAPE", watermark=True)

        page: Page = self._open_admin_page("style-package")
        try:
            app: Frame = self._app(page, "style-package")

            expect(app.get_by_role("combobox", name=PAPER_SIZE, exact=True)).to_have_value("A3")
            expect(app.get_by_role("combobox", name=ORIENTATION, exact=True)).to_have_value("Landscape")
            expect(app.locator(WEIGHT)).to_have_value("35")
            expect(app.locator(WATERMARK)).to_be_checked()
        finally:
            page.close()

    def test_style_package_page_saves_what_is_chosen(self) -> None:
        self._save_style_package(DEFAULT, paperSize="A3")

        page: Page = self._open_admin_page("style-package")
        try:
            app: Frame = self._app(page, "style-package")
            # Not before the style package is read: it would replace what was chosen
            expect(app.get_by_role("combobox", name=PAPER_SIZE, exact=True)).to_have_value("A3")

            self._choose(app, ORIENTATION, "Landscape")
            app.locator(WATERMARK).check()
            app.locator(WEIGHT).fill("65")

            self._save(app)
        finally:
            page.close()

        saved: JsonDict = self._setting(PdfExporterFeature.STYLE_PACKAGE)
        self.assertEqual("LANDSCAPE", saved["orientation"])
        self.assertTrue(saved["watermark"])
        self.assertEqual(65, saved["weight"])
        # What was not touched is saved as it was
        self.assertEqual("A3", saved["paperSize"])

    def test_style_package_page_adds_a_style_package(self) -> None:
        # The other tests of the project choose among the style packages it has
        self.addCleanup(self._delete_setting, PdfExporterFeature.STYLE_PACKAGE, ADDED)

        page: Page = self._open_admin_page("style-package")
        try:
            app: Frame = self._app(page, "style-package")
            selected: Locator = app.get_by_role("combobox", name=SELECTED, exact=True)
            expect(selected).to_have_value(DEFAULT)

            app.get_by_title(ADD_NEW).click()
            app.get_by_label(NAME_OF_NEW).fill(ADDED)
            app.locator(".config-edit-row").get_by_role("button", name=SAVE_NAME, exact=True).click()

            # The page turns to the style package it has just made
            expect(selected).to_have_value(ADDED)
        finally:
            page.close()

        self.assertIn(ADDED, self._names_of_style_packages())

    def test_weights_page_lists_the_style_packages_by_weight(self) -> None:
        self._save_weighted_style_packages()

        page: Page = self._open_admin_page("style-package-weights")
        try:
            app: Frame = self._app(page, "style-package-weights")

            # The heaviest one is the first, which is the one the export form preselects
            expect(app.locator(NAMES_BY_WEIGHT)).to_have_text([HEAVIER, DEFAULT, LIGHTER])
            expect(app.get_by_label(f"Weight of {HEAVIER}")).to_have_value("60")
        finally:
            page.close()

    def test_weights_page_saves_the_weight_typed(self) -> None:
        self._save_weighted_style_packages()

        page: Page = self._open_admin_page("style-package-weights")
        try:
            app: Frame = self._app(page, "style-package-weights")
            expect(app.locator(NAMES_BY_WEIGHT)).to_have_count(3)
            app.get_by_label(f"Weight of {LIGHTER}").fill("70")

            self._save(app)
        finally:
            page.close()

        weights: dict[str, float] = self._weights()
        self.assertEqual(70, weights[LIGHTER])
        self.assertEqual(60, weights[HEAVIER])

    def test_weights_page_saves_the_order_the_style_packages_are_moved_into(self) -> None:
        self._save_weighted_style_packages()

        page: Page = self._open_admin_page("style-package-weights")
        try:
            app: Frame = self._app(page, "style-package-weights")
            names: Locator = app.locator(NAMES_BY_WEIGHT)
            expect(names).to_have_text([HEAVIER, DEFAULT, LIGHTER])

            app.get_by_role("button", name=f"Move {LIGHTER} up", exact=True).click()
            expect(names).to_have_text([HEAVIER, LIGHTER, DEFAULT])

            self._save(app)
        finally:
            page.close()

        # The order is what the weights say, so the weights are what is saved
        weights: dict[str, float] = self._weights()
        self.assertGreater(weights[HEAVIER], weights[LIGHTER])
        self.assertGreater(weights[LIGHTER], weights[DEFAULT])

    def _save_style_package(self, name: str, **settings: JsonValue) -> None:
        data: JsonDict = self._default_setting(PdfExporterFeature.STYLE_PACKAGE)
        data.update(settings)
        self._save_setting(PdfExporterFeature.STYLE_PACKAGE, data, name=name)

    def _save_weighted_style_packages(self) -> None:
        """Save a style package on each side of the default one, which weighs 50."""
        for name, weight in ((HEAVIER, 60), (LIGHTER, 40)):
            self.addCleanup(self._delete_setting, PdfExporterFeature.STYLE_PACKAGE, name)
            self._save_style_package(name, weight=weight)

    def _names_of_style_packages(self) -> list[str]:
        names: Response = self._api().get_style_packages_names(scope=self.scope)
        self.assertEqual(HTTPStatus.OK, names.status_code, names.text)
        return [package["name"] for package in names.json()]

    def _weights(self) -> dict[str, float]:
        read: Response = self._api().get_style_package_weights(scope=self.scope)
        self.assertEqual(HTTPStatus.OK, read.status_code, read.text)
        weights: list[JsonDict] = read.json()
        return {str(package["name"]): cast("float", package["weight"]) for package in weights}
