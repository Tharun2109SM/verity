#!/bin/sh
set -eu
run=$(.runtime/bin/python -c 'from backend.common import *; print(read(ROOT/"backend/plan.json")["id"])')
mkdir -p "results/$run"
docker run --rm --network none --read-only --cap-drop=all --security-opt=no-new-privileges --platform linux/amd64 --tmpfs /tmp \
 -v "$PWD/backend:/app/backend:ro" -v "$PWD/scripts/score.py:/app/score.py:ro" -v "$PWD/evaluation:/app/evaluation:ro" \
 -v "$PWD/private/offline:/app/private/offline:ro" -v "$PWD/results/$run:/app/results/$run" -w /app \
 -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim-bookworm python -m score
