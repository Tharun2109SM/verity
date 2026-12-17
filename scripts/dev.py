"""Local preview with independent process environments. Starts no paid jobs."""

import os
import secrets
import signal
import subprocess
import sys
import time

from backend.common import ROOT, read, save


def main():
    path = ROOT / ".local-store/access.json"
    if not path.exists():
        save(
            path,
            {
                k: secrets.token_hex(32)
                for k in [
                    "RECORD_SECRET",
                    "INTERNAL_SECRET",
                    "OWNER_ACCESS",
                    "RESEARCH_ACCESS",
                ]
            },
        )
    settings = read(path)
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL")
    }
    common = dict(env, INTERNAL_SECRET=settings["INTERNAL_SECRET"])
    api = dict(common, RECORD_SECRET=settings["RECORD_SECRET"], VERITY_LOCAL="1")
    if "--live" in sys.argv:
        api.update(
            {
                k: v
                for k, v in os.environ.items()
                if k
                in (
                    "OPENAI_API_KEY",
                    "OPENAI_MODEL",
                    "MAX_OPENAI_CALLS",
                    "ALLOW_FIXTURE_OPENAI",
                    "CALLS_PER_MINUTE",
                )
            }
        )
    web = dict(
        common,
        BACKEND_URL="http://127.0.0.1:8022/",
        OWNER_ACCESS=settings["OWNER_ACCESS"],
        RESEARCH_ACCESS=settings["RESEARCH_ACCESS"],
        NEXT_TELEMETRY_DISABLED="1",
    )
    children = []

    def stop(*args):
        for c in children:
            if c.poll() is None:
                c.terminate()
        for c in children:
            c.wait(timeout=15)

    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    try:
        children.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "backend.api:app",
                    "--port",
                    "8022",
                    "--host",
                    "127.0.0.1",
                    "--no-access-log",
                ],
                cwd=ROOT,
                env=api,
            )
        )
        children.append(
            subprocess.Popen(
                [
                    "node",
                    "node_modules/next/dist/bin/next",
                    "start",
                    "-H",
                    "127.0.0.1",
                    "-p",
                    "3000",
                ],
                cwd=ROOT / "frontend",
                env=web,
            )
        )
        print(
            "Use username research and RESEARCH_ACCESS from .local-store/access.json",
            flush=True,
        )
        while all(c.poll() is None for c in children):
            time.sleep(1)
    finally:
        stop()


if __name__ == "__main__":
    main()
