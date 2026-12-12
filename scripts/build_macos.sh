#!/bin/bash
set -euo pipefail
python scripts/build_desktop.py --output "${1:-dist}" --work "${2:-build}"
