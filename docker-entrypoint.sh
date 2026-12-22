#!/bin/sh
# Start as root only long enough to make the data folder writable (Home Assistant mounts /data owned by root, and a
# plain volume may be owned by anyone), then run the app as the unprivileged "app" user.
set -e
if [ "$(id -u)" = "0" ]; then
  mkdir -p "$CONCIERGE_DATA"
  chown -R app:app "$CONCIERGE_DATA"
  exec setpriv --reuid=app --regid=app --init-groups "$@"
fi
exec "$@"
