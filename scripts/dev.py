"""Local preview with independent process environments. Starts no paid jobs."""

import os
import re
import secrets
import signal
import subprocess
import sys
import time

from backend.common import ROOT, read, save


def main():
    v3 = "--v3" in sys.argv
    api_port, web_port = ("8063", "3063") if v3 else ("8022", "3000")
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
    if (
        "--live" in sys.argv
        and (ROOT / ".local-store/activation-v2/ledger.json").is_file()
    ):
        raise SystemExit(
            "This checkout has an active dollar ledger. Start with --metered."
        )
    settings = read(path)
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL")
    }
    common = dict(env, INTERNAL_SECRET=settings["INTERNAL_SECRET"])
    api = dict(common, RECORD_SECRET=settings["RECORD_SECRET"], VERITY_LOCAL="1")
    server = [
        "uvicorn",
        "backend.api:app",
        "--port",
        api_port,
        "--host",
        "127.0.0.1",
        "--no-access-log",
    ]
    if "--metered" in sys.argv:
        if os.getenv("VERITY_AUTHORIZED_USD") != "2":
            raise SystemExit("Metered session requires an explicit USD 2 ceiling")
        api["VERITY_AUTHORIZED_USD"] = "2"
        api["VERITY_PORT"] = api_port
        if v3 and os.environ.get("VERITY_COMPARISON"):
            api["VERITY_COMPARISON"] = os.environ["VERITY_COMPARISON"]
        server = ["scripts.meter"]
    elif "--live" in sys.argv:
        # Read only server variables. Never source shell commands from the file.
        file = ROOT / ".env"
        options = {}
        if file.is_file():
            for line in file.read_text().splitlines():
                match = re.fullmatch(
                    r"(?:export )?([A-Z_0-9]+)\s*=\s*(.*)", line.strip()
                )
                if match:
                    options[match[1]] = match[2].split("#", 1)[0].strip(" '\\\"")
        if "CALLS_PER_MINUTE" in options:
            options["CALLS_PER_MINUTE"] = options["CALLS_PER_MINUTE"].removesuffix(".")
        api.update(
            {
                k: v
                for k, v in {**options, **os.environ}.items()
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
        BACKEND_URL=f"http://127.0.0.1:{api_port}/",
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
                [sys.executable, "-m", *server],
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
                    web_port,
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
