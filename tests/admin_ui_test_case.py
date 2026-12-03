from __future__ import annotations

import time
from http import HTTPStatus
from typing import TYPE_CHECKING, cast

from playwright.sync_api import expect

from tests.constants import SUPPORTED_FEATURES
from tests.export_form_ui_test_case import TOAST, PolarionPageTestCase
from tests.pdf_exporter_test_case import PdfExporterTestCase


if TYPE_CHECKING:
    from playwright.sync_api import Frame, Page
    from python_sbb_polarion.extensions.pdf_exporter import PolarionPdfExporterApi
    from python_sbb_polarion.types import JsonDict
    from requests import Response


# The node of the extension in the administration of Polarion
ADMINISTRATION: str = "administration/pdf-export"
# The pages of the app, which all but one of the entries open: the one to show is named by its feature
APP: str = "/polarion/pdf-exporter-app/ui/app/index.html"
# How long Polarion takes to put the page of an entry into its frame
FRAME_TIMEOUT_SECONDS: float = 30
FRAME_POLL_INTERVAL_MS: int = 100

DEFAULT: str = "Default"
SAVE: str = "Save data"
CANCEL: str = "Cancel editing and revert to last persisted state"
REVISIONS: str = "Toggle list of revisions"
REVERT_TO_REVISION: str = "Revert to this revision"
CONFIRM: str = "OK"
SAVED: str = "Data successfully saved."


class AdminUiTestCase(PolarionPageTestCase, PdfExporterTestCase):  # ty: ignore[invalid-generic-class]
    """Opens the pages of the administration of the extension, as the menu of Polarion does, in the project of the tests.

    The tests of the REST API read and save the settings themselves, so they tell nothing of a page which
    shows another setting than the one saved, or saves another one than it shows.
    """

    def setUp(self) -> None:
        super().setUp()
        # The tests of other classes export from this project too, and not each of them starts from the defaults
        self.addCleanup(self.reinit_all_settings, features=SUPPORTED_FEATURES, scope=self.scope)

    def _open_admin_page(self, entry: str) -> Page:
        """Open the page an entry of the menu leads to, in the project, whose settings the test owns."""
        return self._open_page(f"/polarion/#/project/{self.project_id}/{ADMINISTRATION}/{entry}")

    def _app(self, page: Page, feature: str) -> Frame:
        """The page of the app which Polarion shows for an entry of the menu."""
        return self._frame(page, self._address_of_app(feature))

    @staticmethod
    def _server(page: Page) -> str:
        """The address of the server, as the page which is open has it."""
        return page.url.split("/polarion/", maxsplit=1)[0]

    @staticmethod
    def _address_of_app(feature: str) -> str:
        return f"{APP}?feature={feature}&"

    @staticmethod
    def _frame(page: Page, address: str) -> Frame:
        """The frame Polarion shows a page of the administration in, which is told by its address: the frames have no names."""
        deadline: float = time.monotonic() + FRAME_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            for frame in page.frames:
                if address in frame.url:
                    return frame
            page.wait_for_timeout(FRAME_POLL_INTERVAL_MS)
        raise AssertionError(f"no frame of '{page.url}' shows '{address}': {[frame.url for frame in page.frames]}")

    @staticmethod
    def _save(app: Frame) -> None:
        """Save what the page shows, and wait until the page says it is saved."""
        app.get_by_title(SAVE).click()
        expect(app.locator(TOAST).filter(has_text=SAVED).first).to_be_visible()

    @staticmethod
    def _confirm(app: Frame) -> None:
        """Say yes to what the page asks."""
        app.get_by_role("dialog").get_by_role("button", name=CONFIRM, exact=True).click()

    @staticmethod
    def _choose(app: Frame, label: str, option: str) -> None:
        """Choose an option of a dropdown of the page, which is a list of its own and not the one of the browser."""
        app.get_by_role("combobox", name=label, exact=True).click()
        app.get_by_role("option", name=option, exact=True).click()

    def _api(self) -> PolarionPdfExporterApi:
        # The test case of the UI comes first among the bases and knows of no extension, so the type of the API is named here
        return cast("PolarionPdfExporterApi", self.api())

    def _save_setting(self, feature: str, data: JsonDict, name: str = DEFAULT) -> None:
        saved: Response = self._api().save_setting(feature=feature, name=name, scope=self.scope, data=data)
        self.assertEqual(HTTPStatus.NO_CONTENT, saved.status_code, saved.text)

    def _setting(self, feature: str, name: str = DEFAULT) -> JsonDict:
        return self._api().get_setting_content(feature=feature, name=name, scope=self.scope).json()

    def _default_setting(self, feature: str) -> JsonDict:
        return self._api().get_setting_default_content(feature=feature).json()

    def _delete_setting(self, feature: str, name: str) -> None:
        """Delete a named setting of the project, whether it is there or not."""
        with self.suppress_api_errors():
            self._api().delete_setting(feature=feature, name=name, scope=self.scope)
