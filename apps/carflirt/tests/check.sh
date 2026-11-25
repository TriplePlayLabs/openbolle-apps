#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test*.py' -v
BOLLE_REPO=${BOLLE_REPO:-../bolle}
if [[ -d "$BOLLE_REPO/platform/plugins" ]]; then
 CARFLIRT_REPO="$PWD" python3 -m unittest discover -s "$BOLLE_REPO/platform/plugins" -p 'test_contacten.py' -v
 CARFLIRT_REPO="$PWD" python3 -m unittest discover -s "$BOLLE_REPO/platform/plugins" -p 'test_carflirt.py' -v
else
 echo 'SKIP broker integration: set BOLLE_REPO to the companion platform checkout.'
fi

python3 tools/validate.py
