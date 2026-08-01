import sys
from pathlib import Path

DASHBOARD_UTILS = Path(__file__).resolve().parents[2] / "src" / "dashboard" / "utils"
SCREENER_DIR = Path(__file__).resolve().parents[2] / "src" / "screener"
ANALYTICS_DIR = Path(__file__).resolve().parents[2] / "src" / "analytics"
for p in (DASHBOARD_UTILS, SCREENER_DIR, ANALYTICS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
