from __future__ import annotations

import json
import unittest
from http import HTTPStatus
from typing import TYPE_CHECKING, cast
from urllib.parse import quote

from playwright.sync_api import expect

from tests.constants import PdfExporterFeature
from tests.export_form_ui_test_case import CONVERT_JOBS_PATH, IDS_OF_DIALOG, IDS_OF_PANEL, TOAST, ExportFormUiTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page
    from python_sbb_polarion.extensions.pdf_exporter import PolarionPdfExporterApi
    from python_sbb_polarion.types import JsonDict
    from requests import Response

    from tests.export_form_ui_test_case import Export


DOCUMENT: str = "Testing/Collection Module A"
DEFAULT: str = "Default"
# It shows its settings in the form, and names nothing a switch of the form stands for
BARE_PACKAGE: str = "UI nothing switched on"
SETTINGS_OF_BARE_PACKAGE: JsonDict = {
    "exposeSettings": True,
}
# It names something for every switch of the form which has a dropdown behind it
NAMING_PACKAGE: str = "UI everything switched on"
SETTINGS_OF_NAMING_PACKAGE: JsonDict = {
    "exposeSettings": True,
    "coverPage": DEFAULT,
    "firstPageHeaderFooter": DEFAULT,
    "language": "it",
    "renderComments": "ALL",
}
# It names a CSS the project does not have
PACKAGE_OF_MISSING_CSS: str = "UI CSS which is gone"
MISSING_CSS: str = "UI CSS nobody saved"
SETTINGS_OF_PACKAGE_OF_MISSING_CSS: JsonDict = {
    "exposeSettings": True,
    "css": MISSING_CSS,
}
# The configurations of the project the dropdowns of the form offer next to the default ones
CSS_OF_PROJECT: str = "UI CSS of the project"
HEADER_FOOTER_OF_PROJECT: str = "UI header of the project"
# The dropdowns, by what a user reads next to them. A dropdown behind a switch is named by the switch
COVER_PAGE: str = "Cover page"
CSS: str = "CSS:"
HEADER_FOOTER: str = "Header/Footer:"
FIRST_PAGE_HEADER_FOOTER: str = "First page header/footer"
LANGUAGE: str = "Language"
COMMENTS_RENDERING: str = "Comments rendering"
ROLES: str = "Workitem roles"
ROLE_DIRECTION: str = "Link role direction"
STICKY_NOTES_WARNING: str = "Be aware that comments rendered in PDF as sticky notes are not compliant with any of PDF/A variants"
# A switch of the form with the dropdown behind it: the id of the checkbox and the name of the dropdown
SWITCHES: tuple[tuple[str, str], ...] = (
    ("cover-page-checkbox", COVER_PAGE),
    ("first-page-header-footer-checkbox", FIRST_PAGE_HEADER_FOOTER),
    ("localization", LANGUAGE),
    ("render-comments", COMMENTS_RENDERING),
)


class PdfExporterExportFormDependentFieldsUiTest(ExportFormUiTestCase):
    """A dropdown of the export form which depends on something else of the form follows it.

    A dropdown behind a switch is there while the switch is on, and only then is its value exported. The
    direction of the link roles is exported with a role alone. The dropdowns of the configurations offer
    what the project has. A style package picked sets every one of them anew.

    A test of the REST API sends the request itself, so it tells nothing of a form which exports a value
    its switch has hidden, drops the one the user picked before switching off and on, or shows one
    configuration and exports another.

    The dialog and the Document Properties sidebar render one form, and each keeps a state of its own,
    so each is driven.
    """

    def setUp(self) -> None:
        super().setUp()
        self._create_style_package(BARE_PACKAGE, SETTINGS_OF_BARE_PACKAGE)
        self._create_style_package(NAMING_PACKAGE, SETTINGS_OF_NAMING_PACKAGE)

    def test_dialog_shows_a_dropdown_while_its_switch_is_on_and_exports_it_only_then(self) -> None:
        self._check_dropdown_follows_its_switch(IDS_OF_DIALOG)

    def test_document_properties_panel_shows_a_dropdown_while_its_switch_is_on_and_exports_it_only_then(self) -> None:
        self._check_dropdown_follows_its_switch(IDS_OF_PANEL)

    def test_dialog_keeps_what_was_picked_in_a_dropdown_while_its_switch_is_off(self) -> None:
        self._check_choice_is_kept_while_switched_off(IDS_OF_DIALOG)

    def test_document_properties_panel_keeps_what_was_picked_in_a_dropdown_while_its_switch_is_off(self) -> None:
        self._check_choice_is_kept_while_switched_off(IDS_OF_PANEL)

    def test_dialog_switches_on_what_the_style_package_names_and_off_again_with_another_package(self) -> None:
        self._check_package_sets_switches_and_dropdowns(IDS_OF_DIALOG)

    def test_document_properties_panel_switches_on_what_the_style_package_names_and_off_again_with_another_package(self) -> None:
        self._check_package_sets_switches_and_dropdowns(IDS_OF_PANEL)

    def test_dialog_exports_no_direction_of_link_roles_without_a_role(self) -> None:
        self._check_direction_is_not_exported_without_a_role(IDS_OF_DIALOG)

    def test_document_properties_panel_exports_no_direction_of_link_roles_without_a_role(self) -> None:
        self._check_direction_is_not_exported_without_a_role(IDS_OF_PANEL)

    def test_dialog_exports_the_role_picked_with_its_direction(self) -> None:
        self._check_role_is_exported_with_its_direction(IDS_OF_DIALOG)

    def test_document_properties_panel_exports_the_role_picked_with_its_direction(self) -> None:
        self._check_role_is_exported_with_its_direction(IDS_OF_PANEL)

    def test_dialog_offers_the_configurations_of_the_project_and_exports_the_ones_picked(self) -> None:
        self._check_configurations_of_project_are_offered_and_exported(IDS_OF_DIALOG)

    def test_document_properties_panel_offers_the_configurations_of_the_project_and_exports_the_ones_picked(self) -> None:
        self._check_configurations_of_project_are_offered_and_exported(IDS_OF_PANEL)

    # A defect of pdf-exporter: the dropdown falls back to the default CSS for show alone, and the form goes
    # on exporting the name of the style package, so the export fails with a CSS the user never saw
    @unittest.expectedFailure
    def test_dialog_exports_the_configuration_it_shows_where_the_one_of_the_style_package_is_gone(self) -> None:
        self._check_configuration_shown_is_exported_where_the_named_one_is_gone(IDS_OF_DIALOG)

    # A defect of pdf-exporter: the dropdown falls back to the default CSS for show alone, and the form goes
    # on exporting the name of the style package, so the export fails with a CSS the user never saw
    @unittest.expectedFailure
    def test_document_properties_panel_exports_the_configuration_it_shows_where_the_one_of_the_style_package_is_gone(self) -> None:
        self._check_configuration_shown_is_exported_where_the_named_one_is_gone(IDS_OF_PANEL)

    def test_dialog_warns_of_sticky_notes_while_they_are_asked_for(self) -> None:
        self._check_sticky_notes_are_warned_of_while_asked_for(IDS_OF_DIALOG)

    def test_document_properties_panel_warns_of_sticky_notes_while_they_are_asked_for(self) -> None:
        self._check_sticky_notes_are_warned_of_while_asked_for(IDS_OF_PANEL)

    def _check_dropdown_follows_its_switch(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, BARE_PACKAGE)
            form: Locator = self._form(page, ids)

            # The options of the comments belong to their dropdown, and come and go with it
            expect(form.locator(f"#{ids}render-comments-options")).to_have_count(0)
            checkbox: str
            dropdown: str
            for checkbox, dropdown in SWITCHES:
                expect(form.locator(f"#{ids}{checkbox}")).not_to_be_checked()
                expect(form.get_by_role("combobox", name=dropdown, exact=True)).to_be_hidden()
                form.locator(f"#{ids}{checkbox}").check()
                expect(form.get_by_role("combobox", name=dropdown, exact=True)).to_be_visible()
            expect(form.locator(f"#{ids}render-comments-options")).to_be_visible()

            # Two of the four are switched off again, each with a value in its dropdown
            form.locator(f"#{ids}first-page-header-footer-checkbox").uncheck()
            form.locator(f"#{ids}localization").uncheck()
            expect(form.get_by_role("combobox", name=FIRST_PAGE_HEADER_FOOTER, exact=True)).to_be_hidden()
            expect(form.get_by_role("combobox", name=LANGUAGE, exact=True)).to_be_hidden()

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual(DEFAULT, export.params.get("coverPage"))
        self.assertEqual("OPEN", export.params.get("renderComments"))
        # What is switched off is left out of the request, whatever its dropdown holds
        self.assertNotIn("firstPageHeaderFooter", export.params)
        self.assertNotIn("language", export.params)

    def _check_choice_is_kept_while_switched_off(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, BARE_PACKAGE)
            form: Locator = self._form(page, ids)

            form.locator(f"#{ids}render-comments").check()
            self._pick(page, form, COMMENTS_RENDERING, "All")
            form.locator(f"#{ids}localization").check()
            self._pick(page, form, LANGUAGE, "Français")

            form.locator(f"#{ids}render-comments").uncheck()
            form.locator(f"#{ids}localization").uncheck()
            form.locator(f"#{ids}render-comments").check()
            form.locator(f"#{ids}localization").check()

            expect(form.locator(f"#{ids}render-comments-selector")).to_have_value("ALL")
            expect(form.locator(f"#{ids}language")).to_have_value("fr")

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual("ALL", export.params.get("renderComments"))
        self.assertEqual("fr", export.params.get("language"))

    def _check_package_sets_switches_and_dropdowns(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            form: Locator = self._form(page, ids)

            # First the package which switches nothing on, so the other one has something to change
            self._pick_style_package(page, ids, BARE_PACKAGE)
            expect(form.locator(f"#{ids}render-comments")).not_to_be_checked()

            self._pick_style_package(page, ids, NAMING_PACKAGE)
            checkbox: str
            dropdown: str
            for checkbox, dropdown in SWITCHES:
                expect(form.locator(f"#{ids}{checkbox}")).to_be_checked()
                expect(form.get_by_role("combobox", name=dropdown, exact=True)).to_be_visible()
            expect(form.locator(f"#{ids}cover-page-selector")).to_have_value(DEFAULT)
            expect(form.locator(f"#{ids}first-page-header-footer-selector")).to_have_value(DEFAULT)
            expect(form.locator(f"#{ids}language")).to_have_value("it")
            expect(form.locator(f"#{ids}render-comments-selector")).to_have_value("ALL")

            # Another package takes back what this one switched on, and what the user picked with it
            self._pick(page, form, LANGUAGE, "Français")
            self._pick_style_package(page, ids, BARE_PACKAGE)
            for checkbox, dropdown in SWITCHES:
                expect(form.locator(f"#{ids}{checkbox}")).not_to_be_checked()
                expect(form.get_by_role("combobox", name=dropdown, exact=True)).to_be_hidden()

            self._pick_style_package(page, ids, NAMING_PACKAGE)
            expect(form.locator(f"#{ids}language")).to_have_value("it")

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual(DEFAULT, export.params.get("coverPage"))
        self.assertEqual(DEFAULT, export.params.get("firstPageHeaderFooter"))
        self.assertEqual("it", export.params.get("language"))
        self.assertEqual("ALL", export.params.get("renderComments"))

    def _check_direction_is_not_exported_without_a_role(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, BARE_PACKAGE)
            form: Locator = self._form(page, ids)

            # The two dropdowns of the roles are in the form only while their switch is on
            expect(form.get_by_role("combobox", name=ROLES, exact=True)).to_have_count(0)
            expect(form.get_by_role("combobox", name=ROLE_DIRECTION, exact=True)).to_have_count(0)
            form.locator(f"#{ids}selected-roles").check()
            expect(form.get_by_role("combobox", name=ROLES, exact=True)).to_be_visible()
            self._pick(page, form, ROLE_DIRECTION, "Direct only")

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual([], export.params.get("linkedWorkitemRoles"))
        # A direction says nothing without a role to follow in it
        self.assertNotIn("linkRoleDirection", export.params)

    def _check_role_is_exported_with_its_direction(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, BARE_PACKAGE)
            form: Locator = self._form(page, ids)

            form.locator(f"#{ids}selected-roles").check()
            # Whichever role the project has first: the list of several stays open after a choice
            form.get_by_role("combobox", name=ROLES, exact=True).click()
            page.get_by_role("option").first.click()
            page.keyboard.press("Escape")
            picked: list[str] = form.locator(f"#{ids}roles-selector").evaluate("select => [...select.selectedOptions].map(option => option.value)")
            self.assertEqual(1, len(picked), picked)
            self._pick(page, form, ROLE_DIRECTION, "Reverse only")

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual(picked, export.params.get("linkedWorkitemRoles"))
        self.assertEqual("REVERSE", export.params.get("linkRoleDirection"))

    def _check_configurations_of_project_are_offered_and_exported(self, ids: str) -> None:
        self._save_configuration_of_project(PdfExporterFeature.CSS, CSS_OF_PROJECT)
        self._save_configuration_of_project(PdfExporterFeature.HEADER_FOOTER, HEADER_FOOTER_OF_PROJECT)

        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, BARE_PACKAGE)
            form: Locator = self._form(page, ids)

            self._pick(page, form, CSS, CSS_OF_PROJECT)
            # The header of the first page is one of the headers, so its dropdown offers the same ones
            form.locator(f"#{ids}first-page-header-footer-checkbox").check()
            self._pick(page, form, FIRST_PAGE_HEADER_FOOTER, HEADER_FOOTER_OF_PROJECT)

            export: Export = self._export_through(page, export_button.click)
        finally:
            page.close()

        self.assertEqual(CSS_OF_PROJECT, export.params.get("css"))
        self.assertEqual(HEADER_FOOTER_OF_PROJECT, export.params.get("firstPageHeaderFooter"))
        # What the user left alone is exported as the package has it
        self.assertEqual(DEFAULT, export.params.get("headerFooter"))

    def _check_configuration_shown_is_exported_where_the_named_one_is_gone(self, ids: str) -> None:
        self._create_style_package(PACKAGE_OF_MISSING_CSS, SETTINGS_OF_PACKAGE_OF_MISSING_CSS)

        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            export_button: Locator = self._show(page, ids)
            self._pick_style_package(page, ids, PACKAGE_OF_MISSING_CSS)

            # The dropdown has no such option, so it shows the default one
            expect(self._form(page, ids).locator(f"#{ids}css-selector")).to_have_value(DEFAULT)

            # The request alone: an export with a CSS nobody saved ends with no file to wait for
            with page.expect_request(lambda request: request.method == "POST" and request.url.endswith(CONVERT_JOBS_PATH)) as convert_request:
                export_button.click()
            export_params: JsonDict = json.loads(convert_request.value.post_data or "{}")
        finally:
            page.close()

        self.assertEqual(DEFAULT, export_params.get("css"))

    def _check_sticky_notes_are_warned_of_while_asked_for(self, ids: str) -> None:
        page: Page = self.ui_browser.open_page(self._document_path(quote(DOCUMENT)))
        try:
            self._show(page, ids)
            self._pick_style_package(page, ids, BARE_PACKAGE)
            form: Locator = self._form(page, ids)
            # Wherever on the page: which of the two forms reports is not what is tested here
            warning: Locator = page.locator(TOAST, has_text=STICKY_NOTES_WARNING)

            form.locator(f"#{ids}render-comments").check()
            expect(warning).to_have_count(0)
            form.locator(f"#{ids}render-native-comments").check()
            expect(warning).to_have_count(1)

            # The warning belongs to the checkbox, and is taken back with it
            form.locator(f"#{ids}render-native-comments").uncheck()
            expect(warning).to_have_count(0)
        finally:
            page.close()

    def _save_configuration_of_project(self, feature: str, name: str) -> None:
        """Save a named configuration of the project with what the default one holds, and delete it after the test."""
        # The test case of the UI comes first among the bases and knows of no extension, so the type of the API is named here
        api: PolarionPdfExporterApi = cast("PolarionPdfExporterApi", self.api())
        default_content: Response = api.get_setting_default_content(feature=feature)
        saved: Response = api.save_setting(feature=feature, name=name, scope=self.scope, data=default_content.json())
        self.assertEqual(HTTPStatus.NO_CONTENT, saved.status_code, saved.text)
        self.addCleanup(api.delete_setting, feature=feature, name=name, scope=self.scope)
