"""Run the Fleet catalog through the shared hosted acceptance entry point."""

import os
from pathlib import Path
import sys


if __name__ == "__main__":
    entry = Path(__file__).resolve().parents[1] / "matrix.py"
    os.execv(sys.executable, [sys.executable, str(entry), "--suite", "fleet", *sys.argv[1:]])
