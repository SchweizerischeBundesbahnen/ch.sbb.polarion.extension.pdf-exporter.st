"""The admin password of the Polarion container the harness starts, read out of the container.

Since Polarion 2612 the installer generates a random admin password, and the image the gate runs
(``polarion:2612-0``) was built before the image passed one of its own. The harness signs in as
admin/admin -- ``INITIAL_LOGIN`` in ``python_sbb_polarion.testing.testcontainers_helper`` -- so the
license activation of its container setup answers 401 and no case runs.

The password is read here instead of being replaced. Polarion reads its secrets once, when it starts,
so writing the store or the password hashes while the container boots disturbs the start itself, and
writing them after it has started races the harness, which raises on the first 401 it sees.

The store is read with the secrets-cli of the image, the way its own ``bin/sm_post_process.sh`` does.
This replaces a method of the harness, so a signature change upstream breaks the run rather than the
gate: the proper home for it is a password parameter of the harness, or an image which sets one.
"""

from __future__ import annotations

import os
import sys
import time
from typing import TYPE_CHECKING

from python_sbb_polarion.core.base import PolarionRestApiConnection
from python_sbb_polarion.core.factory import ExtensionApiFactory
from python_sbb_polarion.testing.testcontainers_helper import INITIAL_LOGIN, TestContainersHelper


if TYPE_CHECKING:
    from python_sbb_polarion.extensions.admin_utility import PolarionAdminUtilityApi
    from testcontainers.core.container import BytesExecResult, DockerContainer


# The key the installer stores the admin password under, and the paths of the image which holds it
ADMIN_PASSWORD_KEY: str = "polarion.admin.user.password.key"
SECRETS_CLI: str = "/opt/polarion/polarion/secrets-cli/secrets-cli.sh"
SECRETS_MANAGER_CONFIG: str = "/opt/polarion/etc/secrets-manager/secrets-manager-config.json"

# The read happens seconds after the container started, while Polarion still reads the store itself,
# so a first attempt which finds it busy is retried rather than ending the run.
READ_ATTEMPTS: int = 5
READ_PAUSE_IN_SEC: int = 3


def read_admin_password(container: DockerContainer) -> str:
    """The admin password of a running Polarion container.

    Args:
        container: The container of the harness, which runs the command.

    Returns:
        The password of the admin user, as the secrets store of the container holds it.

    Raises:
        RuntimeError: Where the secrets-cli did not answer with a password on any attempt.
    """
    # The cli prompts for the master key without this, and a prompt on a closed stdin ends the run
    # with a message which names neither the key nor the cli.
    command: str = f"export SECRET_MANAGER_CONFIG_PATH={SECRETS_MANAGER_CONFIG}; {SECRETS_CLI} get --key {ADMIN_PASSWORD_KEY} --non-interactive"
    password: str = ""
    failure: str = ""
    for attempt in range(READ_ATTEMPTS):
        if attempt:
            time.sleep(READ_PAUSE_IN_SEC)
        result: BytesExecResult = container.exec(["bash", "-c", command])
        text: str = result.output.decode("utf-8", errors="replace")
        if result.exit_code != 0:
            failure = f"exit {result.exit_code}; {text}"
            continue
        # The value is the last line the cli writes: a warning of the store goes before it.
        lines: list[str] = [line.strip() for line in text.splitlines() if line.strip()]
        if not lines:
            failure = "the secrets-cli answered with no password"
            continue
        password = lines[-1]
        break
    if not password:
        raise RuntimeError(f"the admin password could not be read from the container after {READ_ATTEMPTS} attempts: {failure}")
    # So a traceback or a log line of a later step cannot carry the password into the run log.
    if os.environ.get("GITHUB_ACTIONS") == "true":
        sys.stdout.write(f"::add-mask::{password}\n")
        sys.stdout.flush()
    return password


def use_generated_admin_password(helper: TestContainersHelper) -> None:
    """Make the container setup of a harness sign in with the password of its own container.

    Does nothing where no container is started: a run against a prepared Polarion is given a token.

    Args:
        helper: The harness whose container setup is replaced.
    """
    if not os.environ.get("TC_POLARION_IMAGE_NAME"):
        return

    def setup_polarion_container(base_url: str) -> str:
        # Set by the harness before it calls this, so the container is there to be asked.
        container: DockerContainer | None = helper.polarion_container
        if container is None:
            raise RuntimeError("the harness has no Polarion container to read the admin password from")
        connection: PolarionRestApiConnection = PolarionRestApiConnection(url=base_url, username=INITIAL_LOGIN, password=read_admin_password(container))
        admin_utility_api: PolarionAdminUtilityApi = ExtensionApiFactory.get_extension_api_by_name(extension_name="admin-utility", polarion_connection=connection)
        # The wait and the token are the harness's own: only the password it signs in with changes.
        TestContainersHelper.wait_for_start_and_activate(admin_utility_api)
        return TestContainersHelper.issue_security_token(admin_utility_api)

    # On the instance, so the harness's own method stays what it is for every other run.
    helper.setup_polarion_container = setup_polarion_container
