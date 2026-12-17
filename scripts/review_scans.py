"""Read historical review facts without re-running retired OCR."""
import re

from backend.common import ROOT
from scripts.quality import numeric

BASE = ROOT / "private/v22/scans"


def facts(text):
    return dict(
        numbers=dict(numeric(text)),
        money=re.findall(r"(?:INR|Rs\.?|₹)\s*[\d.,]+", text, re.I),
        dates=re.findall(
            r"\b\d{1,2}[-./ ](?:[a-zA-Z]{3,9}|\d\d?)[-./ ,]+\d{2,4}\b|\b20\d\d(?:-\d\d)?\b",
            text,
        ),
        percent=re.findall(r"[\d.,]+\s*(?:%|per\s*cent)", text, re.I),
        negatives=re.findall(
            r"\b(?:not|never|no|neither|without|except|non)\b", text, re.I
        ),
    )


if __name__=="__main__":
    print("Use the retained private/v22/scans review. New region reviews run in Custom Dataset.")
