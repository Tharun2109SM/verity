"""Verify an explicitly specified, protected cloud deployment. No paid request by default."""

import os
import re
from urllib.parse import urlsplit

import httpx


def check(ok):
    if not ok:
        raise RuntimeError("Deployment verification failed")


def main():
    origin = os.environ["VERITY_URL"].rstrip("/")
    addr = urlsplit(origin)
    check(
        addr.scheme == "https"
        and not addr.path
        and not addr.query
        and not addr.fragment
        and not addr.username
        and addr.port is None
        and re.fullmatch(r"[\w-]+\.vercel\.app", addr.hostname)
    )
    headers = {}
    if bypass := os.getenv("VERCEL_AUTOMATION_BYPASS_SECRET"):
        headers["x-vercel-protection-bypass"] = bypass
    with httpx.Client(
        base_url=origin,
        headers=headers,
        trust_env=False,
        follow_redirects=False,
        timeout=230,
    ) as client:
        for route in ("/", "/lab"):
            check(client.get(route).status_code == 200)
        check(
            client.post(
                "/api/demo",
                headers={"origin": origin, "X-Verity-Action": "1"},
                json={"action": "summary"},
            )
            .raise_for_status()
            .json()["verified"]
        )
        for route in [
            "/research",
            "/api/health",
            "/api/evaluation",
            "/api/evidence/" + "0" * 24,
            "/api/trace/" + "0" * 32,
        ]:
            check(client.get(route).status_code == 401)
        client.auth = ("research", os.environ["RESEARCH_ACCESS"])
        h = client.get("/api/health").raise_for_status().json()
        check(not h["trust"] and h["counts"]["mixed"] - h["counts"]["clean"] == 20)
        check(client.get("/api/export/summary.json").status_code == 403)
        check(client.post("/api/replay", json={}).status_code == 403)
        if prior := os.getenv("TRACE_TO_VERIFY"):
            check(re.fullmatch(r"[0-9a-f]{32}", prior))
            check(
                client.get("/api/trace/" + prior).raise_for_status().json()["trace_id"]
                == prior
            )
        print("Private access, roles, request checks and snapshot verified")
        if os.getenv("AUTHORIZE_PAID_SMOKE") != "1":
            return
        check(h["live"])
        client.headers.update({"origin": origin, "X-Verity-Action": "1"})
        t = (
            client.post(
                "/api/query",
                json={
                    "mode": "protected",
                    "edition": "2026-01",
                    "question": "Which school offers the BAM programme?",
                },
            )
            .raise_for_status()
            .json()
        )
        check(t["status"] == "answered" and t["refs"] and not t["preview"])
        slot = t["refs"][0]
        check(
            client.get("/api/evidence/" + t["included"][slot])
            .raise_for_status()
            .content.startswith(b"\x89PNG")
        )
        r = (
            client.post("/api/replay", json=dict(trace_id=t["trace_id"], slot=slot))
            .raise_for_status()
            .json()
        )
        check(
            all(
                r.get(k, {}).get("status") not in (None, "error", "refused")
                for k in ("repeat", "without")
            )
        )
        print(
            "Query, page and paired calls completed. Verdict",
            r["verdict"],
            "Private trace",
            t["trace_id"],
        )


if __name__ == "__main__":
    main()
