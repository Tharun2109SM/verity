"""Disposable non-benchmark documents for the walkthrough and regression suite."""

import pymupdf as pdf

from backend.common import ROOT, save


def sample(text, scan=False, encrypted=False):
    with pdf.open() as d:
        p = d.new_page(width=440, height=360)
        for i, line in enumerate(text.splitlines()):
            if scan and i == 0:
                with pdf.open() as image:
                    img = image.new_page(width=400, height=80)
                    img.insert_text((8, 42), line, fontsize=12)
                    p.insert_image(
                        pdf.Rect(20, 10, 420, 90), stream=img.get_pixmap().tobytes()
                    )
            else:
                p.insert_text((20, 40 + i * 75), line, fontsize=12)
        return d.tobytes(
            **(
                dict(
                    encryption=pdf.PDF_ENCRYPT_AES_256, owner_pw="demo", user_pw="demo"
                )
                if encrypted
                else {}
            )
        )


def create():
    dest = ROOT / "tmp/v3-club"
    a = "The equipment loan lasts 14 days.\nClub members are eligible for refunds.\nThe entry fee is 5 dollars."
    for name, data in [
        ("original", sample(a)),
        (
            "edited",
            sample(a.replace("14", "21").replace("are eligible", "are not eligible")),
        ),
        ("addition", sample("The equipment loan lasts 21 days.")),
        ("scan", sample("Size | A 14.11 | B 14.28", True)),
        (
            "mixed",
            sample("Limits | X 4.5 | Y 4.8\nRegular members are eligible.", True),
        ),
        ("locked", sample(a, encrypted=True)),
        ("invalid", b"%PDF-invalid"),
    ]:
        save(dest / (name + ".pdf"), data)


if __name__ == "__main__":
    create()
