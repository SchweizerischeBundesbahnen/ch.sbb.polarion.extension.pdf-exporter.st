#!/usr/bin/env bash
# Reset the Polarion admin password of the container the harness starts, while that container boots.
#
# Since Polarion 2612 the installer generates a random admin password, and the image
# polarion:2612-0 was built before polarion-in-docker passed one. The harness signs in as
# admin/admin (INITIAL_LOGIN in python_sbb_polarion/testing/testcontainers_helper.py), so license
# activation answers 401 and the container setup fails before a case runs. The password is written
# here instead, which needs no new image.
#
# What runs inside the container is what steps 4, 6 and 8 of its own bin/sm_post_process.sh do: the
# secret, then the APR1 hash in polarion_internal.userauthn and polarion_internal.svnauthn. The key
# rotation of steps 9 and 10 is left out: the secrets of this run are already in the store.
#
# Polarion is not restarted. The hash is written while Polarion still boots, so nothing has read the
# old password yet, and PostgreSQL answers long before the REST paths do.
set -euo pipefail

# the password the harness signs in with, not a secret of this repository
readonly ADMIN_PASSWORD=admin
readonly CONTAINER_TIMEOUT_IN_SEC=180
readonly POSTGRES_TIMEOUT_IN_SEC=300
# the port the Polarion PostgreSQL listens on, as its own scripts have it
readonly POSTGRES_PORT=5433

if [ -z "${TC_POLARION_IMAGE_NAME:-}" ]; then
    echo "TC_POLARION_IMAGE_NAME is not set, so the Polarion container cannot be recognized"
    exit 1
fi

container=""
for _ in $(seq "$CONTAINER_TIMEOUT_IN_SEC"); do
    container="$(docker ps --filter "ancestor=$TC_POLARION_IMAGE_NAME" --format '{{.ID}}' | head -n 1)"
    if [ -n "$container" ]; then
        break
    fi
    sleep 1
done
if [ -z "$container" ]; then
    echo "no container of $TC_POLARION_IMAGE_NAME appeared within ${CONTAINER_TIMEOUT_IN_SEC}s"
    exit 1
fi
echo "resetting the admin password of container $container"

# The credentials live in the database, so the update waits for PostgreSQL rather than for Polarion.
postgres_ready=false
for _ in $(seq "$POSTGRES_TIMEOUT_IN_SEC"); do
    if docker exec "$container" bash -c \
        'PGPASSWORD="$POLARION_POSTGRES_PASSWORD" psql -p '"$POSTGRES_PORT"' -U polarion -d polarion_system -c "select 1"' >/dev/null 2>&1; then
        postgres_ready=true
        break
    fi
    sleep 1
done
if [ "$postgres_ready" != true ]; then
    echo "the PostgreSQL of Polarion did not answer within ${POSTGRES_TIMEOUT_IN_SEC}s"
    exit 1
fi

# The value is passed in the environment of the exec rather than in its arguments, so it stays out of
# the process list of the container.
docker exec --interactive --env "NEW_ADMIN_PASSWORD=$ADMIN_PASSWORD" "$container" bash -s -- "$POSTGRES_PORT" <<'REMOTE'
set -euo pipefail
postgres_port="$1"
export POLARION_HOME="${POLARION_HOME:-/opt/polarion}"
# Both are read unset by the library, which this shell runs with `set -u`: bin/sm_post_process.sh
# exports them for the same reason.
export PREFIX="${PREFIX:-}"
export POLARION_LOG="${POLARION_LOG:-/var/log/polarion}"
# The library below logs through messEcho, which etc/functions.sh defines for the installer only.
messEcho() { echo -e "$@" >&2; }
# shellcheck source=/dev/null
. "$POLARION_HOME/bin/source_secrets_manager.sh"
init_secrets_manager
store_or_update_secret_in_manager polarion.admin.user.password.key "$NEW_ADMIN_PASSWORD" update
# The empty host is the sixth argument the library reads without a default: it picks the local
# socket, which is how psql reaches this PostgreSQL inside the container.
store_user_with_password_hash_in_db admin polarion.admin.user.password.key "$postgres_port" "$POLARION_POSTGRES_PASSWORD" userauthn ""
store_user_with_password_hash_in_db admin polarion.admin.user.password.key "$postgres_port" "$POLARION_POSTGRES_PASSWORD" svnauthn ""
# The update runs as root and rewrites the store, which Polarion reads as its own user: a file it
# cannot read would leave it without the secrets of this run and say so in a log line only.
chown -R polarion:psvnadm "$POLARION_HOME/etc/secrets-manager"
REMOTE

echo "the admin password of container $container is the one the harness signs in with"
