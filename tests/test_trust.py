import shutil

import pytest

from backend.common import APPROVED, ROOT, SRC, inventory, read, save, sha
from backend.trust import PIN, Trust, validate
from scripts.approve import demo


def test_demo():
    demo()


def test_digest_and_resign_attack(tmp_path):
    d = tmp_path / "sources"
    a = tmp_path / "signed"
    shutil.copytree(SRC, d)
    shutil.copytree(APPROVED, a)
    t = Trust(a, PIN, d)
    assert not t.error
    row = read(ROOT / "data/indexes/clean.json")[0]
    f = d / inventory()[0]["filename"]
    f.write_bytes(f.read_bytes() + b"changed")
    assert "digest" in t.check(row)
    assert "digest" in Trust(a, PIN, d).error
    m = read(a / "manifest.json")
    m["documents"][0]["sha256"] = sha(f.read_bytes())
    save(a / "manifest.json", m)
    assert "signature" in Trust(a, PIN, d).error


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("page", 999, "page"),
        ("raw", "altered", "raw"),
        ("text", "altered", "normalized"),
        ("snapshot", "new", "snapshot"),
        ("edition", "new", "edition"),
        ("id", "new", "Unknown"),
    ],
)
def test_chunk_and_new_snapshot(engine, field, value, reason):
    r = engine.index["clean"].rows[0]
    assert engine.trust.check(r) is None
    assert reason in engine.trust.check({**r, field: value})


def test_signed_rollback(engine):
    pin = read(PIN)
    with pytest.raises(ValueError, match="Outdated"):
        validate(
            engine.trust.manifest,
            (APPROVED / "signature").read_bytes(),
            dict(pin, version=pin["version"] + 1),
        )


def test_missing_record_closes(tmp_path, engine):
    assert Trust(tmp_path).check(engine.index["clean"].rows[0])
