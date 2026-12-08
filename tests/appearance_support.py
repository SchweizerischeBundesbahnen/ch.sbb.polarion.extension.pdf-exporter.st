"""The `appearance` setting, which says which toolbar buttons the extension draws and which toolbars it opens.

The setting is the single `Default` of the feature, per scope. A project without one reads the Default
Repository setting, so the Default Repository configures every project and a project overrides it by saving
its own. The feature answers its own defaults where nothing is stored, and a read tells the two apart only by
the revisions: the content is answered either way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.constants import PdfExporterFeature


if TYPE_CHECKING:
    from python_sbb_polarion.extensions.pdf_exporter import PolarionPdfExporterApi
    from python_sbb_polarion.types import JsonDict
    from requests import Response


FEATURE: str = PdfExporterFeature.APPEARANCE
# The single setting of the feature, per scope
DEFAULT: str = "Default"
# The Default Repository, which a project without a setting of its own reads
GLOBAL_SCOPE: str = ""

# What the setting holds. A read answers more than this, which is added by the server on the way out
FLAGS: tuple[str, ...] = (
    "liveDocButton",
    "liveReportButton",
    "liveReportAutoExpandTools",
    "classicWikiButton",
    "classicWikiAutoExpandTools",
)


def stored(api: PolarionPdfExporterApi, scope: str) -> JsonDict | None:
    """What the scope holds, or None where it holds nothing and the defaults of the feature stand in."""
    revisions: Response = api.get_setting_revisions(feature=FEATURE, name=DEFAULT, scope=scope)
    if not revisions.json():
        return None
    return flags_of(api.get_setting_content(feature=FEATURE, name=DEFAULT, scope=scope).json())


def defaults(api: PolarionPdfExporterApi) -> JsonDict:
    """What the feature holds where nothing is stored: the three buttons on, both toolbars closed."""
    return flags_of(api.get_setting_default_content(feature=FEATURE).json())


def save(api: PolarionPdfExporterApi, scope: str, content: JsonDict) -> Response:
    return api.save_setting(feature=FEATURE, name=DEFAULT, scope=scope, data=content)


def put_back(api: PolarionPdfExporterApi, scope: str, before: JsonDict | None) -> None:
    """Leave the scope as it was found: a stored setting is written back, an absent one is deleted."""
    if before is None:
        api.delete_setting(feature=FEATURE, name=DEFAULT, scope=scope)
    else:
        save(api, scope, before)


def flags_of(content: JsonDict) -> JsonDict:
    return {flag: content[flag] for flag in FLAGS if flag in content}
