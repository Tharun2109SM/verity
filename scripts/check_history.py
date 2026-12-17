from backend.common import ROOT, read, sha

base = ROOT / "history/qwen-v1"
manifest = read(base / "HASHES.json")
for name, digest in manifest.items():
    path = base / name
    if path.stat().st_mode & 0o222 or sha(path.read_bytes()) != digest:
        raise ValueError("Unexpected historical artifact " + name)
if len((base / "results/predictions.jsonl").read_bytes().splitlines()) != 150:
    raise ValueError("Incomplete history")
print("Historical files verified", len(manifest), "including 150 predictions")
