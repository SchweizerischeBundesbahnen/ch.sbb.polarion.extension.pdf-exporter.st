"""Where the fake webhook stands, seen from Polarion.

A webhook is called by Polarion, not by the tests, so the URL stored in the configuration has to be one the server
reaches. The fake is served by the fake-services extension of that same Polarion, which answers on port 80 inside
its container whatever port the tests reach it under, so the address is its own loopback. A run against a server
which serves elsewhere sets WEBHOOK_BASE_URL.

The address of a webhook nothing answers is built here too. Its port carries no listener, so the connection is
refused at once: an address which is merely unroutable would hold the export for the whole connect timeout.
"""

from __future__ import annotations

import os


DEFAULT_BASE_URL = "http://localhost"
# nothing listens on port 1, so Polarion is refused rather than left waiting
UNREACHABLE_URL = "http://localhost:1/polarion/fake-services/rest/api/webhook/respond"


def base_url() -> str:
    """The address Polarion reaches its own server under."""
    return os.environ.get("WEBHOOK_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def webhook_url(path: str) -> str:
    """The absolute URL of a fake webhook, from the path its query was built into."""
    return f"{base_url()}{path}"
