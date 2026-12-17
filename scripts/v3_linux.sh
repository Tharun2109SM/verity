#!/bin/sh
set -eu
test -d tmp/linux/runtime || { echo 'Install the locked Linux runtime as in scripts/linux.sh first.'; exit 1; }
state="$(mktemp -d "$PWD/tmp/v3-linux.XXXXXX")"
trap 'rm -rf "$state"' EXIT
.runtime/bin/python - "$state" <<'PY'
from backend.common import ROOT,DATA,read,save
import secrets,sys
from pathlib import Path
out=Path(sys.argv[1])
save(out/"key",secrets.token_hex(32).encode())
for name,digest in read(ROOT/"backend/assets.json").items():
 if name.startswith("model/"):save(out/"assets"/digest,(DATA/name).read_bytes())
for p in (DATA/"v3").iterdir():
 if p.name in ["signature","matrix","index.json"] or p.suffix==".pdf":save(out/"v3/cricket"/p.name,p.read_bytes())
PY
for pass in 1 2; do
docker run --rm --read-only --network none --cap-drop=all --security-opt=no-new-privileges --tmpfs /tmp:size=490m --memory=1800m --platform linux/amd64 \
 -v "$PWD/tmp/linux/runtime:/runtime:ro" -v "$state:/state" -v "$PWD/release-v3/service:/app:ro" -v "$PWD/scripts/v3_linux.py:/smoke.py:ro" \
 -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/runtime:/app -w /app python:3.12-slim-bookworm python /smoke.py
done
