"""Authenticated operator uploads directly to a private Vercel Blob store."""

import os

from backend import storage
from backend.common import DATA, ROOT, read, sha


def main():
    if (
        not os.getenv("BLOB_READ_WRITE_TOKEN")
        or storage.local()
        or os.getenv("AUTHORIZE_PRIVATE_UPLOAD") != "1"
    ):
        raise PermissionError(
            "Private Blob credentials and explicit upload permission required"
        )
    for name, digest in read(ROOT / "backend/assets.json").items():
        raw = (DATA / name).read_bytes()
        if sha(raw) != digest:
            raise ValueError("Changed release asset")
        key = "assets/" + digest
        try:
            storage.put(key, raw)
        except storage.Duplicate:
            pass
        if sha(storage.get(key)) != digest:
            raise ValueError("Remote verification failed")
        print("Verified", name)


if __name__ == "__main__":
    main()
