"""Compatibility command for the supplied five-page V2 kit."""

import sys
from pathlib import Path

from scripts.v2 import install

if __name__ == "__main__":
    install(Path(sys.argv[1]).expanduser())
