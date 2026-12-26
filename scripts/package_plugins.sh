#!/usr/bin/env bash
# Package each plugin as a zip in dist/plugins/ (see package.py).
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -B scripts/package.py plugins
