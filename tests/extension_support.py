"""Whether another extension, which some cases need beside the exporter, is installed on the server.

The merge gate installs such an extension itself, through TC_ADDITIONAL_BUNDLES, so a missing one there is a
broken run. The nightly run against a long-lived server may not have it, and leaves the cases out.
"""

from __future__ import annotations

import os
import unittest
from http import HTTPStatus
from typing import TYPE_CHECKING

from python_sbb_polarion.types import Header, MediaType


if TYPE_CHECKING:
    from python_sbb_polarion.core.base import PolarionGenericExtensionApi, PolarionRestApiConnection
    from requests import Response


def installed(extension_api: PolarionGenericExtensionApi) -> bool:
    """Whether the extension answers on this server.

    Polarion answers the path of an extension which is not installed itself, with a page of its own and
    HTTP 200, so the status says nothing. What tells the two apart is the content type: the version of an
    extension which is there is JSON, and the page of one which is not is HTML.
    """
    connection: PolarionRestApiConnection = extension_api.polarion_connection
    connection.set_print_error(False)
    try:
        response: Response = extension_api.get_version()
    except OSError:
        return False
    finally:
        connection.set_print_error(True)
    return response.status_code == HTTPStatus.OK and MediaType.JSON in response.headers.get(Header.CONTENT_TYPE, "")


def requested_by_the_run(bundle: str) -> bool:
    """Whether this run installed the bundle, so a server without it is a broken run rather than one to skip."""
    return bundle in os.environ.get("TC_ADDITIONAL_BUNDLES", "")


def require(extension_api: PolarionGenericExtensionApi, bundle: str) -> None:
    """Leave the cases out where the extension is not installed, and fail where this run installed it.

    Raises:
        RuntimeError: If the run installed the bundle, but the extension does not answer
        unittest.SkipTest: If the run did not install the bundle, and the extension does not answer
    """
    if installed(extension_api):
        return
    missing: str = f"the extension {bundle} is not installed on this server"
    if requested_by_the_run(bundle):
        raise RuntimeError(f"the run installed {bundle} for these cases, but {missing}")
    raise unittest.SkipTest(missing)
