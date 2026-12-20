#!/bin/sh
# Install the hidden scratchpad output. Run as root: install.sh USER
set -eu
[ "$(id -u)" = 0 ] || { echo "Run as root" >&2; exit 1; }
user="${1:?Usage: install.sh USER}"
id "$user" >/dev/null
cd "$(dirname "$0")"
install -m 644 niri-hidden-output.service /etc/systemd/system/niri-hidden-output.service
rule="$(sed "s/@USER@/$user/" 50-niri-hidden-output.rules)"
printf '%s\n' "$rule" | install -m 644 /dev/stdin /etc/polkit-1/rules.d/50-niri-hidden-output.rules
systemctl daemon-reload
