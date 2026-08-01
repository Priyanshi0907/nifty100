import sys
from pathlib import Path

SRC_REPORTS = Path(__file__).resolve().parents[2] / "src" / "reports"
if str(SRC_REPORTS) not in sys.path:
    sys.path.insert(0, str(SRC_REPORTS))
