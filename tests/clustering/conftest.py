import sys
from pathlib import Path

SRC_ANALYTICS = Path(__file__).resolve().parents[2] / "src" / "analytics"
if str(SRC_ANALYTICS) not in sys.path:
    sys.path.insert(0, str(SRC_ANALYTICS))

SRC_SCREENER = Path(__file__).resolve().parents[2] / "src" / "screener"
if str(SRC_SCREENER) not in sys.path:
    sys.path.insert(0, str(SRC_SCREENER))
