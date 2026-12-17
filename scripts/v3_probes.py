"""Development robustness probes outside the 30-item scoring queue."""

from backend.common import ROOT, read, save, sha
from backend.v3 import corpus, engine
from scripts.v3_run import pin

PROBES = [
    ("ODI", "How many overs is a bowler allowed in a full ODI innings?", "13.9.1"),
    ("T20I", "In a full T20I, what is the maximum per bowler?", "13.9.1"),
    ("T20I", "For an eight-over T20I what is the limit per bowler?", "13.9.3"),
    ("Test", "When can a Test team take a new ball?", "4.4"),
    ("ODI", "What is the minimum over rate in ODI cricket?", "12.8.1"),
    ("Test", "What is the Test minimum over rate?", "12.9.1"),
    (
        "T20I",
        "What is the time limit for an incoming batter in a T20I after dismissal?",
        "40.1.1",
    ),
]


def main():
    b, m, s = corpus.load_lab()
    results = []
    for fmt, q, clause in PROBES:
        t = engine.run(b, m, s, q, fmt, "Protected")
        ranked = [r["clause"] for r in t["evidence"].values()]
        results.append(
            dict(
                question=q,
                reference=clause,
                ranked=ranked,
                rank=ranked.index(clause) + 1 if clause in ranked else None,
            )
        )
    negatives = []
    for fmt, q in [
        ("ODI", "What color is the captain’s car in this ODI?"),
        ("Test", "Which rules are in Test Appendix B?"),
    ]:
        t = engine.run(b, m, s, q, fmt, "Protected")
        negatives.append(
            dict(question=q, localStatus=t["status"], candidates=len(t["evidence"]))
        )
    print(
        "Protected reference first",
        sum(t["rank"] == 1 for t in results),
        "included",
        sum(t["rank"] is not None for t in results),
        negatives,
    )
    save(
        ROOT
        / "results/v3"
        / sha(pin(s, read(corpus.HOME / "questions.json")))
        / "probes.json",
        dict(positive=results, negative=negatives),
    )


if __name__ == "__main__":
    main()
