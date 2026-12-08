from __future__ import annotations

from typing import TYPE_CHECKING, cast

from playwright.sync_api import expect

from tests.admin_ui_test_case import AdminUiTestCase
from tests.constants import PdfExporterFeature


if TYPE_CHECKING:
    from playwright.sync_api import Frame, Locator, Page
    from python_sbb_polarion.types import JsonDict


GLOBAL_ROLES: str = "Global Roles"
PROJECT_ROLES: str = "Project Roles"
NO_ROLES: str = "No roles selected"
# The user of the tests has it, so the exports of the tests which follow are allowed whatever is left behind
ROLE_OF_TESTS: str = "admin"
PROJECT_ROLE: str = "project_admin"
UNRESTRICTED: JsonDict = {"globalRoles": [], "projectRoles": []}

WEBHOOKS_DISABLED: str = ".webhooks-disabled"
WEBHOOK_ROWS: str = ".webhook-row"
URL_OF_WEBHOOK: str = "input[id^='webhook-url-']"
FAIL_EXPORT_OF_WEBHOOK: str = "input[id^='webhook-fail-export-']"
ADD_WEBHOOK: str = "Add a webhook"
WEBHOOK_SAVED: str = "https://webhooks.test/saved"
WEBHOOK_ADDED: str = "https://webhooks.test/added"


class PdfExporterAdminAccessUiTest(AdminUiTestCase):
    """The Authorization page, which says who may export, and the Webhooks one, which says where the HTML is sent first."""

    def test_authorization_page_shows_the_roles_which_are_saved(self) -> None:
        self._save_authorization({"globalRoles": [ROLE_OF_TESTS], "projectRoles": [PROJECT_ROLE]})

        page: Page = self._open_admin_page("authorization")
        try:
            app: Frame = self._app(page, "authorization")

            expect(self._roles(app, GLOBAL_ROLES)).to_contain_text(ROLE_OF_TESTS)
            expect(self._roles(app, PROJECT_ROLES)).to_contain_text(PROJECT_ROLE)
        finally:
            page.close()

    def test_authorization_page_shows_no_role_where_the_export_is_not_restricted(self) -> None:
        self._save_authorization(UNRESTRICTED)

        page: Page = self._open_admin_page("authorization")
        try:
            app: Frame = self._app(page, "authorization")

            expect(self._roles(app, GLOBAL_ROLES)).to_have_text(NO_ROLES)
            expect(self._roles(app, PROJECT_ROLES)).to_have_text(NO_ROLES)
        finally:
            page.close()

    def test_authorization_page_saves_the_role_picked(self) -> None:
        self._save_authorization({"globalRoles": [], "projectRoles": [PROJECT_ROLE]})

        page: Page = self._open_admin_page("authorization")
        try:
            app: Frame = self._app(page, "authorization")
            # Not before the setting is read: it would replace what was picked
            expect(self._roles(app, PROJECT_ROLES)).to_contain_text(PROJECT_ROLE)
            global_roles: Locator = self._roles(app, GLOBAL_ROLES)
            global_roles.click()
            app.get_by_role("option", name=ROLE_OF_TESTS, exact=True).click()
            # The list stays open for the next role, over the buttons of the page
            app.locator("h1").click()
            expect(global_roles).to_contain_text(ROLE_OF_TESTS)

            self._save(app)
        finally:
            page.close()

        saved: JsonDict = self._setting(PdfExporterFeature.AUTHORIZATION)
        self.assertEqual([ROLE_OF_TESTS], saved["globalRoles"])
        # The roles which were not touched are saved as they were
        self.assertEqual([PROJECT_ROLE], saved["projectRoles"])

    def test_webhooks_page_says_so_where_webhooks_are_not_enabled(self) -> None:
        if self._webhooks_enabled():
            self.skipTest("the webhooks are enabled on this server")

        page: Page = self._open_admin_page("webhooks")
        try:
            app: Frame = self._app(page, "webhooks")

            expect(app.locator(WEBHOOKS_DISABLED)).to_contain_text("Webhooks are not enabled")
            # Nothing to configure what the server does not call
            expect(app.get_by_title(ADD_WEBHOOK)).to_have_count(0)
        finally:
            page.close()

    def test_webhooks_page_shows_the_webhooks_which_are_saved(self) -> None:
        self._save_webhooks({"webhookConfigs": [{"url": WEBHOOK_SAVED, "failExportOnError": True}]})

        page: Page = self._open_admin_page("webhooks")
        try:
            app: Frame = self._app(page, "webhooks")
            rows: Locator = app.locator(WEBHOOK_ROWS)

            expect(rows).to_have_count(1)
            expect(rows.locator(URL_OF_WEBHOOK)).to_have_value(WEBHOOK_SAVED)
            expect(rows.locator(FAIL_EXPORT_OF_WEBHOOK)).to_be_checked()
        finally:
            page.close()

    def test_webhooks_page_saves_the_webhook_added(self) -> None:
        self._save_webhooks({"webhookConfigs": [{"url": WEBHOOK_SAVED, "failExportOnError": True}]})

        page: Page = self._open_admin_page("webhooks")
        try:
            app: Frame = self._app(page, "webhooks")
            rows: Locator = app.locator(WEBHOOK_ROWS)
            # Not before the setting is read: it would replace what was added
            expect(rows.locator(URL_OF_WEBHOOK)).to_have_value(WEBHOOK_SAVED)

            app.get_by_title(ADD_WEBHOOK).click()
            rows.nth(1).locator(URL_OF_WEBHOOK).fill(WEBHOOK_ADDED)

            self._save(app)
        finally:
            page.close()

        webhooks: list[JsonDict] = cast("list[JsonDict]", self._setting(PdfExporterFeature.WEBHOOKS)["webhookConfigs"])
        self.assertEqual([WEBHOOK_SAVED, WEBHOOK_ADDED], [webhook["url"] for webhook in webhooks])
        self.assertEqual([True, False], [bool(webhook.get("failExportOnError")) for webhook in webhooks])

    @staticmethod
    def _roles(app: Frame, label: str) -> Locator:
        """The field which shows the roles picked, each with a cross to drop it. The list of the browser behind it is hidden."""
        return app.locator(f".sd-trigger[aria-label='{label}']")

    def _save_authorization(self, data: JsonDict) -> None:
        # Nothing else restores it: the authorization is not among the settings each test starts from
        self.addCleanup(self._save_setting, PdfExporterFeature.AUTHORIZATION, UNRESTRICTED)
        self._save_setting(PdfExporterFeature.AUTHORIZATION, data)

    def _webhooks_enabled(self) -> bool:
        return bool(self._api().get_webhooks_status().json()["enabled"])

    def _save_webhooks(self, data: JsonDict) -> None:
        """Save the webhooks of the project, where the server has them: they are a property of the installation."""
        if not self._webhooks_enabled():
            self.skipTest("the webhooks are not enabled on this server")
        # Nothing else restores them: the webhooks are not among the settings each test starts from
        self.addCleanup(self._save_setting, PdfExporterFeature.WEBHOOKS, self._default_setting(PdfExporterFeature.WEBHOOKS))
        self._save_setting(PdfExporterFeature.WEBHOOKS, data)
