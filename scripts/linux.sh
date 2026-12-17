#!/bin/sh
set -eu
mkdir -p tmp/linux/state
if [ ! -d tmp/linux/runtime ]; then
  docker run --rm --platform linux/amd64 -v "$PWD/requirements.txt:/requirements.txt:ro" -v "$PWD/tmp/linux:/out" python:3.12-slim-bookworm python -m pip install --only-binary=:all: --no-compile -r /requirements.txt -t /out/runtime
fi
.runtime/bin/python - <<'PY'
import secrets
from backend.common import *
path=ROOT/"tmp/linux/state"
save(path/"key",secrets.token_bytes(32).hex().encode())
(path/"last").unlink(missing_ok=True)
for n,digest in read(ROOT/"backend/assets.json").items():
    save(path/"assets"/digest,(DATA/n).read_bytes())
PY
for i in 1 2; do
docker run --rm --read-only --network none --cap-drop=all --security-opt=no-new-privileges --tmpfs /tmp:size=490m --memory=1800m --platform linux/amd64 \
 -v "$PWD/tmp/linux/runtime:/runtime:ro" -v "$PWD/tmp/linux/state:/state" -v "$PWD/release/service:/app:ro" -v "$PWD/scripts/linux_smoke.py:/smoke.py:ro" \
 -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/runtime:/app -w /app python:3.12-slim-bookworm python /smoke.py
done
