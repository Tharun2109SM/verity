import io
import re
from functools import lru_cache

import numpy as np
from tokenizers import Tokenizer

from . import applicability as b
from . import policy
from .common import DATA, EDITIONS, IDX, REV, flat, read, sha

PARAMS = {
    "k": 25,
    "included": 5,
    "code_bonus": 0.46,
    "mention_bonus": 0.08,
    "encoder": REV,
    "pooling": "attention-mask mean, L2",
    "limit": 256,
    "metric": "exact inner product",
    "session": "requested or stated session or unknown",
    "query": "hybrid-v2.2",
    "phrase_bonus": 0.19,
    "lexical": 0.24,
    "clause_bonus": 0.62,
    "near_duplicate": 0.93,
}


@lru_cache
def encoder():
    import onnxruntime as ort

    t = Tokenizer.from_file(str(DATA / "model/tokenizer.json"))
    t.enable_padding()
    t.enable_truncation(max_length=PARAMS["limit"])
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 3
    opt.inter_op_num_threads = 1
    return t, ort.InferenceSession(
        str(DATA / "model/model.onnx"),
        sess_options=opt,
        providers=["CPUExecutionProvider"],
    )


def embed(texts):
    t, net = encoder()
    tokens = t.encode_batch(texts)
    inputs = {
        key: np.array([getattr(x, attr) for x in tokens], dtype=np.int64)
        for key, attr in zip(
            ["input_ids", "attention_mask", "token_type_ids"],
            ["ids", "attention_mask", "type_ids"],
        )
    }
    hidden = net.run(None, inputs)[0]
    masked = (hidden * inputs["attention_mask"][:, :, None].astype("float32")).sum(
        axis=1
    )
    return masked / np.linalg.norm(masked, axis=1, keepdims=True)


def scope(q, selected=None):
    found = set()
    for hit in re.finditer(r"\b(20\d\d)[/-](01|07)\b|\b(01|07)/(20\d\d)\b", q):
        year, month = hit[1] or hit[4], hit[2] or hit[3]
        session = year + "-" + month
        if session not in EDITIONS:
            raise ValueError("Session unavailable")
        found.add(session)
    for edition, name in EDITIONS.items():
        month, year = name.split()
        if (
            re.search(rf"\b{month[:3]}(?:{month[3:]})?[\s.,/-]*{year}\b", q, re.I)
            or edition in q
        ):
            found.add(edition)
    if selected:
        found.add(selected)
    if len(found) > 1:
        raise ValueError(
            "Different editions specified. Select one edition or clear the selector."
        )
    for date in re.finditer(r"(?i)\b(jan(?:uary)?|jul(?:y)?)[\s.,/-]*(20\d\d)\b", q):
        month = "01" if date[1].lower().startswith("jan") else "07"
        if date[2] + "-" + month not in EDITIONS:
            raise ValueError("Edition outside the three supplied copies.")
    return next(iter(found), None)


class Search:
    def __init__(self, name, clean=None):
        if name == "mixed":
            clean = clean or Search("clean")
        base = "additional" if name == "mixed" else "clean"
        meta = read(IDX / (base + ".meta"))
        rows = read(IDX / (base + ".json"))
        data = (IDX / (base + ".npy")).read_bytes()
        if (
            meta["rev"] != REV
            or sha(data) != meta["vectors"]
            or sha(rows) != meta["records"]
        ):
            raise ValueError("Index checksum mismatch")
        self.snapshot = meta["snapshot"]
        self.matrix = np.load(io.BytesIO(data), allow_pickle=False)
        self.version = sha(meta)
        self.rows = rows
        if clean:
            self.matrix = np.concatenate((clean.matrix, self.matrix))
            self.rows = clean.rows + rows
            self.version = sha([clean.version, self.version])
            if len(rows) != 20 or clean.snapshot != self.snapshot:
                raise ValueError("Mixed index mismatch")
        self.codes = {r["code"] for r in self.rows if r.get("code")}
        self.by_id = {r["id"]: r for r in self.rows}
        if len(self.by_id) != len(self.rows) or self.matrix.shape != (
            len(self.rows),
            384,
        ):
            raise ValueError("Index shape or duplicate ID")

    def parse(self, q):
        explicit = re.findall(r"\(([A-Z0-9_]+)\)", q.upper())
        return next((w for w in explicit if w in self.codes), None) or next(
            (
                w
                for w in re.findall(r"[A-Z0-9_]+", q.upper())
                if w in self.codes and len(w) >= 3
            ),
            None,
        )

    def pool(self, q, edition):
        code = self.parse(q)
        mention = re.compile(r"\b" + re.escape(code) + r"\b", re.I) if code else None
        query = (
            re.sub(r"(?i)^according to the \w+ 20\d\d IGNOU prospectus,\s*", "", q) or q
        )
        scores = self.matrix @ embed([query])[0]
        field = policy.topic(q)

        def terms(t):
            return set(re.findall(r"[a-z0-9_]{3,}", t.lower())) - {
                "the",
                "for",
                "and",
                "what",
                "2026",
                "2025",
                "prospectus",
                "january",
                "july",
                "according",
                "ignou",
            }

        tokens = terms(query)
        # Boost exact multiword phrases for open prose questions only.
        phrases = []
        if not code and not field:
            words = re.findall(r"[a-z]+", query.lower())
            phrases = [
                " ".join(words[i : i + 3])
                for i in range(len(words) - 2)
                if len(set(words[i : i + 3]) & tokens) >= 2
            ]
        ranked = []
        for r, v in zip(self.rows, scores):
            if edition and (r["edition"] or r.get("claimed_edition")) not in (
                edition,
                None,
            ):
                continue
            bonus = 0
            if code and code == r.get("code"):
                bonus = PARAMS["code_bonus"]
            elif mention and mention.search(r["text"]):
                bonus = PARAMS["mention_bonus"]
            if phrases:
                passage = flat(r["raw"]).lower()
                bonus += PARAMS["phrase_bonus"] * min(
                    2, sum(s in passage for s in phrases)
                )
            coverage = len(tokens & terms(r["text"])) / max(len(tokens), 1)
            if field in policy.POLICIES and policy.extract(r["raw"], field):
                bonus += PARAMS["clause_bonus"]
            if field == "concurrent" and policy.match(
                "specified programmes|simultaneous registration", r["raw"]
            ):
                bonus += 0.38
            ranked.append((float(v) + bonus + coverage * PARAMS["lexical"], r))
        ranked.sort(key=lambda x: -x[0])
        kept = []
        for score, r in ranked:
            words = terms(r["raw"])
            key = (r["edition"] or r.get("claimed_edition"), r.get("code"))
            if any(
                key == other
                and words
                and len(words & bag) / len(words | bag) > PARAMS["near_duplicate"]
                and b.polarity(item["raw"]) == b.polarity(r["raw"])
                and b.operator(item["raw"]) == b.operator(r["raw"])
                and re.findall(
                    r"\b(?:before|after|except|unless|only|optional|mandatory|annual|total|theory|practical|minimum|maximum|twice|once|semester)\b",
                    item["raw"].lower(),
                )
                == re.findall(
                    r"\b(?:before|after|except|unless|only|optional|mandatory|annual|total|theory|practical|minimum|maximum|twice|once|semester)\b",
                    r["raw"].lower(),
                )
                and b.digits(item["raw"]) == b.digits(r["raw"])
                and re.findall(r"\d+", r["raw"]) == re.findall(r"\d+", item["raw"])
                for other, bag, item in kept
            ):
                continue
            kept.append(
                (key, words, dict(r, rank=len(kept) + 1, score=round(score, 6)))
            )
            if len(kept) == PARAMS["k"]:
                break
        return [item for _, _, item in kept]
