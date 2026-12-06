#!/usr/bin/env bash
# Starts the archived Streamlit prototype. It shares backend/core with the API, so backend/ goes on the import path.
#   bash legacy/streamlit-prototype/run-legacy.sh      (after: .venv/bin/pip install -r legacy/streamlit-prototype/requirements.txt)
set -e
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
[ -x "$root/.venv/bin/streamlit" ] || { echo "Install it first: $root/.venv/bin/pip install -r $here/requirements.txt"; exit 1; }
cd "$here"
PYTHONPATH="$root/backend" exec "$root/.venv/bin/streamlit" run app.py \
  --server.address=127.0.0.1 --server.headless=true --browser.gatherUsageStats=false
