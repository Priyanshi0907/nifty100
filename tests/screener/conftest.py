import sys
from pathlib import Path

SRC_SCREENER = Path(__file__).resolve().parents[2] / "src" / "screener"
SRC_ANALYTICS = Path(__file__).resolve().parents[2] / "src" / "analytics"
for p in (SRC_SCREENER, SRC_ANALYTICS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
