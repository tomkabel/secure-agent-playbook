#!/usr/bin/env bash
# Package each skill as a self-contained zip in dist/skills/ (see package.py).
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -B scripts/package.py skills
