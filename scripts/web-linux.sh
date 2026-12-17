#!/bin/sh
set -eu
docker run --rm --platform linux/amd64 -v "$PWD/release/frontend:/in:ro" -e NEXT_TELEMETRY_DISABLED=1 node:22-bookworm sh -ec 'mkdir /app; cp -R /in/. /app; cd /app; npm ci --no-audit --no-fund; npm run build; du -sk .next/server; test -e .next/BUILD_ID'
