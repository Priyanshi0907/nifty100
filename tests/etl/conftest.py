import sys
from pathlib import Path

SRC_ETL = Path(__file__).resolve().parents[2] / "src" / "etl"
if str(SRC_ETL) not in sys.path:
    sys.path.insert(0, str(SRC_ETL))
