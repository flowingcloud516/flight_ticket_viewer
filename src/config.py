from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOGIC_FILE = DATA_DIR / "convenience_logic.json"
OUTPUT_DIR = PROJECT_ROOT / "output"


DEFAULT_CONVENIENCE_LOGIC = {
    "上海": ["无锡", "常州", "嘉兴"],
    "成都": ["重庆"],
}
