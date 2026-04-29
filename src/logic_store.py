from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from .config import DATA_DIR, DEFAULT_CONVENIENCE_LOGIC, LOGIC_FILE


class ConvenienceLogicStore:
    def __init__(self, file_path: Path = LOGIC_FILE) -> None:
        self.file_path = file_path
        self._ensure_file()

    def _ensure_file(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self.save_logic(DEFAULT_CONVENIENCE_LOGIC)

    def load_logic(self) -> Dict[str, List[str]]:
        with self.file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        normalized: Dict[str, List[str]] = {}
        for city, nearby in data.items():
            if not isinstance(nearby, list):
                continue
            normalized[city] = [str(item) for item in nearby if str(item).strip()]
        return normalized

    def save_logic(self, logic: Dict[str, List[str]]) -> None:
        with self.file_path.open("w", encoding="utf-8") as f:
            json.dump(logic, f, ensure_ascii=False, indent=2)

    def add_rule(self, city: str, nearby_city: str) -> None:
        logic = self.load_logic()
        logic.setdefault(city, [])
        if nearby_city not in logic[city]:
            logic[city].append(nearby_city)
        self.save_logic(logic)

    def remove_rule(self, city: str, nearby_city: str) -> None:
        logic = self.load_logic()
        if city not in logic:
            return
        logic[city] = [item for item in logic[city] if item != nearby_city]
        if not logic[city]:
            logic.pop(city, None)
        self.save_logic(logic)
