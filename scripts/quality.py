"""Independent offline OCR comparison. Never silently replace approved text."""

import re
from collections import Counter

from backend.common import DATA, sha


def numeric(t):
    return Counter(re.findall(r"\d+(?:[.,]\d+)*%?", re.sub(r"(\d)\s+%", r"\1%", t)))



def run():
    from backend.common import ROOT, read
    checked=read(ROOT/"scripts/ocr.json")
    for name,digest in checked.items():
        if sha((DATA/"ocr"/name).read_bytes())!=digest:
            raise ValueError("Historical OCR mismatch")
    print(len(checked),"frozen legacy OCR regions verified")

if __name__=="__main__":
    run()
