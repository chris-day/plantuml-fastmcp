#!/usr/bin/env ksh
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
exec "$root/.venv/bin/zensical" "$@"
