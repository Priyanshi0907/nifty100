import sys
from pathlib import Path

SRC_NLP = Path(__file__).resolve().parents[2] / "src" / "nlp"
if str(SRC_NLP) not in sys.path:
    sys.path.insert(0, str(SRC_NLP))
