"""FastAPI entry point shared by Git and packaged Vercel deployments."""

import os

os.environ["VERITY_HOSTED"] = "1"

from backend.api import app as app  # noqa: E402
