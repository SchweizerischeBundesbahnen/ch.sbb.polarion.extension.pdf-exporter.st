"""Webhooks, seen from a running Polarion.

The unit tests of the extension settle every branch with mocks: the status, the body, the position of the webhook
in its configuration, the option which decides whether a failure stops the export. What they cannot show is that
Polarion really calls the address a configuration names, sends what the webhook expects, carries on with what it
answers, and reports a refusal to the user. That is what these cases are for.

The webhook is the fake of the fake-services extension, installed in the same Polarion. The answer is chosen by the
query of the URL stored in the configuration, so a case needs no service of its own, and the calls the fake
recorded are what proves which credentials an export resolved and what HTML the second webhook was given.

The run needs two things of the server: the fake-services extension, and ``webhooks.enabled`` set to true in
polarion.properties. Without either, no webhook is called at all, which the first assertion of every case names.
"""

from __future__ import annotations

import base64
import unittest
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from tests import pdf_probe, webhook_support
from tests.constants import PdfExporterFeature
from tests.pdf_exporter_test_case import PdfExporterTestCase
from tests.webhook_support import UNREACHABLE_URL, webhook_url


if TYPE_CHECKING:
    from python_sbb_polarion.extensions.fake_services import PolarionFakeServicesApi
    from python_sbb_polarion.types import JsonDict, JsonValue
    from requests import Response


CONFIGURATION_NAME: str = "Default"
MARKER: str = "First webhook was here"
SECOND_MARKER: str = "Second webhook was here too"
REFUSAL: str = "The document is not approved for export"
# what the extension cuts a refusal down to, plus the three dots which say that it did
MAX_REFUSAL_LENGTH: int = 500
NO_CALL_HINT: str = "no webhook was called: check that fake-services is installed, that webhooks.enabled is true and that WEBHOOK_BASE_URL points at the server itself"


class PdfExporterWebhookTest(PdfExporterTestCase):
    """Cases for the webhooks an export passes through."""

    fake_services_api: PolarionFakeServicesApi

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.fake_services_api = cls.create_extension_api("fake-services")
        cls._require_a_prepared_server()

    @classmethod
    def _require_a_prepared_server(cls) -> None:
        """Leave the cases out where the server was not prepared for them, and fail where this run prepared it.

        The merge gate installs fake-services and enables the webhooks itself, so a missing piece there is a
        broken run: a skip would leave a required check green over cases which measured nothing. The nightly
        run against a long-lived server prepares neither, and leaves them out the way the UI cases do without
        a user.
        """
        missing: str | None = None
        if not webhook_support.installed(cls.fake_services_api):
            missing = "the fake-services extension is not installed on this server"
        elif not cls.extension_api.get_webhooks_status().json()["enabled"]:
            missing = "the webhooks are not enabled on this server"
        if missing is None:
            return
        if webhook_support.requested_by_the_run():
            raise RuntimeError(f"the run installed fake-services for these cases, but {missing}")
        raise unittest.SkipTest(missing)

    def setUp(self) -> None:
        super().setUp()
        # one bucket per case, so the calls of a case are its own even where cases run side by side
        self.key: str = f"{self._testMethodName}_{uuid4().hex}"
        self.vault_keys: list[str] = []
        self.addCleanup(self._clean_up)

    def _clean_up(self) -> None:
        self.fake_services_api.delete_webhook_calls(self.key)
        for vault_key in self.vault_keys:
            self.admin_utility_api.delete_vault_record(vault_key)

    # =========================================================================
    # A webhook which answers
    # =========================================================================

    def test_an_export_passes_through_a_webhook(self) -> None:
        self._save_webhooks([self._webhook()])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)
        call: JsonDict = self._single_call()
        self.assertIn(self.project_id, str(call["exportParams"]), "the webhook is told which document is exported")
        self.assertGreater(int(str(call["htmlLength"])), 0, "the webhook is given the HTML of the document")
        self.assertIn("<body", str(call["html"]), "the webhook is given a whole page, not a fragment")

    def test_what_a_webhook_answers_is_what_is_exported(self) -> None:
        self._save_webhooks([self._webhook(append=f"<p>{MARKER}</p>")])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)
        self.assertIn(MARKER, self._text_of(response.content))

    def test_a_webhook_is_waited_for(self) -> None:
        """A webhook may take its time: only the connection is bounded, not the answer."""
        self._save_webhooks([self._webhook(delay_millis=1000, append=f"<p>{MARKER}</p>")])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)
        self.assertIn(MARKER, self._text_of(response.content))

    def test_the_second_webhook_is_given_what_the_first_answered(self) -> None:
        self._save_webhooks(
            [
                self._webhook(append=f"<p>{MARKER}</p>"),
                self._webhook(append=f"<p>{SECOND_MARKER}</p>"),
            ]
        )

        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)
        calls: list[JsonDict] = self._calls()
        self.assertEqual(2, len(calls), NO_CALL_HINT)
        self.assertNotIn(MARKER, str(calls[0]["html"]), "the first webhook is given the document as it was")
        self.assertIn(MARKER, str(calls[1]["html"]), "the second webhook is given what the first one answered")
        text: str = self._text_of(response.content)
        self.assertIn(MARKER, text)
        self.assertIn(SECOND_MARKER, text)

    # =========================================================================
    # Credentials out of the vault
    # =========================================================================

    def test_basic_credentials_are_taken_from_the_vault(self) -> None:
        user: str
        password: str
        user, password = self._vault_record()

        self._save_webhooks([self._webhook(auth_type="BASIC_AUTH", auth_token_name=self.vault_keys[0])])
        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)
        encoded: str = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.assertEqual(f"Basic {encoded}", self._single_call()["authorization"])

    def test_a_bearer_token_is_taken_from_the_vault(self) -> None:
        password: str
        _, password = self._vault_record()

        self._save_webhooks([self._webhook(auth_type="BEARER_TOKEN", auth_token_name=self.vault_keys[0])])
        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)
        self.assertEqual(f"Bearer {password}", self._single_call()["authorization"])

    def test_a_webhook_without_credentials_is_called_unauthenticated(self) -> None:
        self._save_webhooks([self._webhook()])

        self._export()

        self.assertIsNone(self._single_call()["authorization"])

    # =========================================================================
    # A webhook which fails, and the export carries on
    # =========================================================================

    def test_a_refusal_leaves_the_export_untouched(self) -> None:
        self._save_webhooks([self._webhook(status=HTTPStatus.INTERNAL_SERVER_ERROR, body=REFUSAL)])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code, "a webhook which may fail does not stop the export")
        self._single_call()
        self.assertNotIn(REFUSAL, self._text_of(response.content), "what a refusal says is not exported")

    def test_a_webhook_which_cannot_be_reached_leaves_the_export_untouched(self) -> None:
        self._save_webhooks([self._unreachable_webhook(fail_export_on_error=False)])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)

    def test_a_failing_webhook_does_not_stop_the_one_after_it(self) -> None:
        self._save_webhooks(
            [
                self._webhook(status=HTTPStatus.INTERNAL_SERVER_ERROR, body=REFUSAL),
                self._webhook(append=f"<p>{SECOND_MARKER}</p>"),
            ]
        )

        response: Response = self._export()

        self.assertEqual(HTTPStatus.OK, response.status_code)
        self.assertEqual(2, len(self._calls()), NO_CALL_HINT)
        self.assertIn(SECOND_MARKER, self._text_of(response.content))

    # =========================================================================
    # A webhook which fails, and the export stops
    # =========================================================================

    def test_a_refusal_which_explains_itself_is_what_the_user_is_shown(self) -> None:
        self._save_webhooks([self._webhook(status=HTTPStatus.INTERNAL_SERVER_ERROR, body=REFUSAL, fail_export_on_error=True)])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.INTERNAL_SERVER_ERROR, response.status_code)
        self.assertEqual(REFUSAL, self._message_of(response))

    def test_a_refusal_which_explains_nothing_is_reported_by_position(self) -> None:
        self._save_webhooks([self._webhook(status=HTTPStatus.SERVICE_UNAVAILABLE, fail_export_on_error=True)])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.INTERNAL_SERVER_ERROR, response.status_code)
        self.assertEqual(
            f"Export stopped by webhook 1 of configuration '{CONFIGURATION_NAME}', which returned HTTP {HTTPStatus.SERVICE_UNAVAILABLE.value}",
            self._message_of(response),
        )

    def test_the_position_of_the_refusing_webhook_is_the_one_it_has(self) -> None:
        self._save_webhooks(
            [
                self._webhook(),
                self._webhook(status=HTTPStatus.SERVICE_UNAVAILABLE, fail_export_on_error=True),
            ]
        )

        response: Response = self._export()

        self.assertEqual(HTTPStatus.INTERNAL_SERVER_ERROR, response.status_code)
        self.assertIn("webhook 2", self._message_of(response))

    def test_a_long_refusal_is_cut_down(self) -> None:
        self._save_webhooks([self._webhook(status=HTTPStatus.INTERNAL_SERVER_ERROR, body_size=MAX_REFUSAL_LENGTH * 2, fail_export_on_error=True)])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.INTERNAL_SERVER_ERROR, response.status_code)
        message: str = self._message_of(response)
        self.assertEqual(MAX_REFUSAL_LENGTH + len("..."), len(message))
        self.assertTrue(message.endswith("..."), "a refusal which was cut says so")

    def test_a_webhook_which_cannot_be_reached_stops_the_export(self) -> None:
        self._save_webhooks([self._unreachable_webhook(fail_export_on_error=True)])

        response: Response = self._export()

        self.assertEqual(HTTPStatus.INTERNAL_SERVER_ERROR, response.status_code)
        message: str = self._message_of(response)
        self.assertIn(f"Export stopped by webhook 1 of configuration '{CONFIGURATION_NAME}'", message)
        self.assertIn("could not be called", message)
        # the kind of the failure, never the address: a URL may carry credentials in its query
        self.assertNotIn(UNREACHABLE_URL, message)

    # =========================================================================
    # Helpers
    # =========================================================================

    def _webhook(
        self,
        *,
        fail_export_on_error: bool = False,
        auth_type: str | None = None,
        auth_token_name: str | None = None,
        **answer: Any,
    ) -> JsonValue:
        """A configured webhook pointing at the fake, with the query which decides how it answers."""
        return {
            "url": webhook_url(self.fake_services_api.webhook_respond_path(self.key, **answer)),
            "authType": auth_type,
            "authTokenName": auth_token_name,
            "failExportOnError": fail_export_on_error,
        }

    def _unreachable_webhook(self, *, fail_export_on_error: bool) -> JsonValue:
        return {
            "url": UNREACHABLE_URL,
            "authType": None,
            "authTokenName": None,
            "failExportOnError": fail_export_on_error,
        }

    def _save_webhooks(self, webhook_configs: list[JsonValue]) -> None:
        data: JsonDict = {
            "webhookConfigs": webhook_configs,
        }
        response: Response = self.api().save_setting(
            feature=PdfExporterFeature.WEBHOOKS,
            data=data,
            name=CONFIGURATION_NAME,
            scope=self.scope,
        )
        self.assertEqual(HTTPStatus.NO_CONTENT, response.status_code)

    def _vault_record(self) -> tuple[str, str]:
        """A vault record of this case, removed again when it ends."""
        vault_key: str = f"webhook_st_{uuid4().hex}"
        user: str = f"user_{uuid4().hex[:8]}"
        password: str = f"password_{uuid4().hex[:8]}"
        response: Response = self.admin_utility_api.create_vault_record(vault_key, user, password)
        self.assertEqual(HTTPStatus.OK, response.status_code)
        self.vault_keys.append(vault_key)
        return user, password

    def _export(self) -> Response:
        return self._convert(
            project_id=self.project_id,
            location_path=self.DOCUMENT_LOCATION,
            custom_export_params={"webhooks": CONFIGURATION_NAME},
            print_error=False,
        )

    def _calls(self) -> list[JsonDict]:
        calls: list[JsonDict] = self.fake_services_api.get_webhook_calls(self.key).json()
        return calls

    def _single_call(self) -> JsonDict:
        calls: list[JsonDict] = self._calls()
        self.assertEqual(1, len(calls), NO_CALL_HINT)
        return calls[0]

    def _message_of(self, response: Response) -> str:
        return str(response.json().get("message", ""))

    def _text_of(self, pdf: bytes) -> str:
        with pdf_probe.open_pdf(pdf) as document:
            return " ".join(" ".join(pdf_probe.text(page) for page in document).split())
