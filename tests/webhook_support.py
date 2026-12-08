"""Where the fake webhook stands, seen from Polarion.

A webhook is called by Polarion, not by the tests, so the URL stored in the configuration has to be one the server
reaches. The fake is served by the fake-services extension of that same Polarion, which answers on port 80 inside
its container whatever port the tests reach it under, so the address is its own loopback. A run against a server
which serves elsewhere sets WEBHOOK_BASE_URL.

The address of a webhook nothing answers is built here too. Its port carries no listener, so the connection is
refused at once: an address which is merely unroutable would hold the export for the whole connect timeout.

Whether a server is prepared for these cases at all is asked here as well. The merge gate installs fake-services
and enables the webhooks itself, so a missing piece there is a broken run; the nightly run against a long-lived
server prepares neither and leaves the cases out.
"""

from __future__ import annotations

import os
from http import HTTPStatus
from typing import TYPE_CHECKING

from python_sbb_polarion.types import Header, MediaType


if TYPE_CHECKING:
    from python_sbb_polarion.core.base import PolarionGenericExtensionApi, PolarionRestApiConnection
    from requests import Response


DEFAULT_BASE_URL = "http://localhost"
# nothing listens on port 1, so Polarion is refused rather than left waiting
UNREACHABLE_URL = "http://localhost:1/polarion/fake-services/rest/api/webhook/respond"


def base_url() -> str:
    """The address Polarion reaches its own server under."""
    return os.environ.get("WEBHOOK_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def webhook_url(path: str) -> str:
    """The absolute URL of a fake webhook, from the path its query was built into."""
    return f"{base_url()}{path}"


# The bundle the run installs for these cases, as TC_ADDITIONAL_BUNDLES names it
FAKE_SERVICES_BUNDLE = "ch.sbb.polarion.extension.fake-services"


def installed(fake_services_api: PolarionGenericExtensionApi) -> bool:
    """Whether the fake-services extension answers on this server.

    Polarion answers the path of an extension which is not installed itself, with a page of its own and
    HTTP 200, so the status says nothing. What tells the two apart is the content type: the version of an
    extension which is there is JSON, and the page of one which is not is HTML.
    """
    connection: PolarionRestApiConnection = fake_services_api.polarion_connection
    connection.set_print_error(False)
    try:
        response: Response = fake_services_api.get_version()
    except OSError:
        return False
    finally:
        connection.set_print_error(True)
    return response.status_code == HTTPStatus.OK and MediaType.JSON in response.headers.get(Header.CONTENT_TYPE, "")


def requested_by_the_run() -> bool:
    """Whether this run installed fake-services, so a server without it is a broken run rather than one to skip."""
    return FAKE_SERVICES_BUNDLE in os.environ.get("TC_ADDITIONAL_BUNDLES", "")
