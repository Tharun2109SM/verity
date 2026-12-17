"""Run --reference only in the previous pinned SentenceTransformers environment."""

import sys

import numpy as np

from backend.common import DATA, ROOT, save

holdout = [
    "Where should I return library books?",
    "Can I update my mailing address online?",
    "Are tutorials delivered by radio?",
    "What is a study centre?",
    "Which faculties offer teacher training?",
    "How are disability services coordinated?",
    "The convocation and degree certificates",
    "Is there a mobile app for lessons?",
    "Course code and practicals for chemistry",
    "How can I change an examination centre?",
    "Is the campus open on public holidays?",
    "Where are the job placement notices?",
]
base = ROOT / "tmp/holdout.npy"
if "--reference" in sys.argv:
    from sentence_transformers import SentenceTransformer

    m = SentenceTransformer(str(DATA / "model"), local_files_only=True, device="cpu")
    np.save(base, m.encode(holdout, normalize_embeddings=True))
else:
    from backend.search import embed

    a = np.load(base, allow_pickle=False)
    b = embed(holdout)
    cosine = np.sum(a * b, axis=1)
    result = dict(
        queries=len(a), min_cosine=float(min(cosine)), max_abs=float(abs(a - b).max())
    )
    if (DATA / "indexes/clean.npy").exists():
        m = np.load(DATA / "indexes/clean.npy", allow_pickle=False)
        result["same_top1"] = int(((a @ m.T).argmax(1) == (b @ m.T).argmax(1)).sum())
    print(result)
    if result["min_cosine"] < 0.99999:
        raise ValueError("Incompatible embedding space")
    save(ROOT / "results/agreement.json", result)
