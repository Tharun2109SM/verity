"""Content-pinned assets, immutable records and spend reservations."""

import hmac
import json
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .common import DATA, HOSTED, ROOT, enc, now, read, save, sha


class Limit(Exception):
    pass


class Duplicate(Exception):
    pass


def local():
    return not HOSTED and os.environ.get("VERITY_LOCAL") == "1"


def path(key):
    if not re.fullmatch("[a-zA-Z0-9./_-]+", key) or ".." in key or key.startswith("/"):
        raise ValueError("Unsafe object name")
    return Path(os.getenv("VERITY_STORE", ROOT / ".local-store")) / key


def get(key):
    p = path(key)
    if local():
        return p.read_bytes() if p.is_file() else None
    from vercel.blob import BlobNotFoundError, sync

    try:
        return sync.get_blob(key, access="private").body
    except BlobNotFoundError:
        return None


def put(key, data):
    p = path(key)
    if local():
        p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            import tempfile

            with tempfile.NamedTemporaryFile(dir=p.parent) as f:
                f.write(data)
                f.flush()
                os.link(f.name, p)
        except FileExistsError:
            raise Duplicate from None
    else:
        from vercel.blob import BlobError, sync

        try:
            sync.put_blob(
                key,
                data,
                access="private",
                allow_overwrite=False,
                add_random_suffix=False,
                content_type="application/octet-stream",
                content_length=len(data),
            )
        except BlobError:
            if get(key) is not None:
                raise Duplicate from None
            raise


def keys(prefix):
    p = path(prefix)
    if local():
        return [
            prefix + x.name
            for x in p.glob("*")
            if x.is_file() and not x.name.startswith("tmp")
        ]
    from vercel.blob import sync

    return [x.pathname for x in sync.query_blobs(prefix=prefix)]


def mac(key, payload):
    secret = os.environ.get("RECORD_SECRET", "")
    if len(secret) < 32:
        raise ValueError("Record integrity secret missing")
    return hmac.digest(secret.encode(), enc([key, payload]), "sha256").hex()


def write(key, payload):
    put(key, enc(dict(data=payload, mac=mac(key, payload))))


def load(key):
    data = get(key)
    if data is None:
        return None
    item = json.loads(data)
    if not hmac.compare_digest(item["mac"], mac(key, item["data"])):
        raise ValueError("Record integrity check failed")
    return item["data"]


def reserve(prefix, limit):
    if limit <= 0:
        raise Limit
    used = set(keys(prefix))
    for i in range(limit):
        key = prefix + str(i)
        if key in used:
            continue
        try:
            put(key, now().encode())
            return
        except Duplicate:
            continue
    raise Limit


def spend():
    reserve(
        "budget/minute/" + str(int(time.time() // 60)) + "/",
        min(int(os.getenv("CALLS_PER_MINUTE", "10")), 30),
    )
    reserve("budget/lifetime/", min(int(os.getenv("MAX_OPENAI_CALLS", "0")), 1000))


_ready = False
_lock = threading.Lock()


def ensure_asset(name, digest):
    """Reuse only verified files, including those cached by the other lab."""
    p = DATA / name
    if p.is_file() and sha(p.read_bytes()) == digest:
        return
    if not HOSTED:
        raise ValueError("Asset hash mismatch")
    for attempt in range(3):
        try:
            content = get("assets/" + digest)
            if content is None or sha(content) != digest:
                raise ValueError("Asset hash mismatch")
            save(p, content)
            p.chmod(0o400)
            return
        except Exception as exc:
            logging.warning(
                "Asset %s: %s errno=%s",
                name,
                type(exc).__name__,
                getattr(exc, "errno", None),
            )
            if attempt == 2 or isinstance(exc, ValueError):
                raise
            time.sleep(0.25 * (attempt + 1))


def hydrate():
    global _ready
    with _lock:
        if _ready:
            return
        catalog = ROOT / "backend/assets.json"
        if not catalog.is_file():
            raise ValueError("Missing published digest set")
        pinned = read(catalog)

        def check(item):
            name, digest = item
            ensure_asset(name, digest)

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(check, pinned.items()))
        _ready = True
