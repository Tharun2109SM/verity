from ..common import enc

# Nanodollars. Reserve at uncached standard rates, using byte length plus a
# generous allowance for schema and service framing. Output includes reasoning.
CAP = 2_000_000_000
REQUEST_LIMIT = 1000
MODEL = "gpt-5.4-2026-03-05"
RATES = dict(input=2500, cached=250, output=15000)


class Halt(BaseException):
    """Propagate a stop without turning it into a scored model refusal."""


def amount(usage):
    i, o = usage["input_tokens"], usage["output_tokens"]
    c = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0)
    if not (0 <= c <= i and 0 <= o and i + o == usage["total_tokens"]):
        raise ValueError("Inconsistent token receipt")
    return (i - c) * RATES["input"] + c * RATES["cached"] + o * RATES["output"]


def bound(req):
    # One renderer-owned crop, up to 1800px. Keep text requests on the original envelope.
    if isinstance(req.get("input"), list):
        import base64
        import struct

        from backend.v3.vision import PROMPT, SCHEMA

        content = req["input"][0]["content"]
        if (
            len(req["input"]) != 1
            or len(content) != 2
            or req.get("instructions") != PROMPT
            or req["text"]["format"]["schema"] != SCHEMA
            or content[1].get("detail") != "high"
            or content[1].get("type") != "input_image"
            or len(enc(req)) > 12000000
        ):
            raise Halt("Invalid image request")
        image = base64.b64decode(
            content[1]["image_url"].split(",", 1)[1], validate=True
        )
        if image[1:4] != b"PNG" or max(struct.unpack(">II", image[16:24])) > 1800:
            raise Halt("Image exceeds reservation")
        return bound(dict(req, input=content[0]["text"])) + 8192 * RATES["input"]

    if (
        req["model"] != MODEL
        or req.get("tools")
        or req.get("store") is not False
        or not 1 <= req["max_output_tokens"] <= 2400
        or len(enc(req)) > 24000
    ):
        raise Halt("Outside authorized request envelope")
    return (len(enc(req)) + 2048) * RATES["input"] + req["max_output_tokens"] * RATES[
        "output"
    ]
