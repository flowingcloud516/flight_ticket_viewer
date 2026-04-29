from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd

from .config import OUTPUT_DIR
from .models import FlightRecord

# Excel 列顺序与中文表头（与 FlightRecord 字段一一对应）
_EXCEL_COLUMNS: list[tuple[str, str]] = [
    ("origin_city", "出发城市"),
    ("destination_city", "到达城市"),
    ("flight_date", "出发日期"),
    ("departure_time", "起飞时间"),
    ("arrival_time", "降落时间"),
    ("departure_airport", "起飞机场"),
    ("arrival_airport", "降落机场"),
    ("min_price", "最低票价"),
    ("airline", "执飞航司"),
    ("flight_number", "航班号"),
    ("aircraft_model", "飞机机型"),
    ("is_codeshare", "是否共享航班"),
]


class ExcelExporter:
    def __init__(self, output_dir: Path = OUTPUT_DIR) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, records: Iterable[FlightRecord], filename: str | None = None) -> Path:
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"ctrip_flights_{ts}.xlsx"
        path = self.output_dir / filename
        rows: list[dict[str, str]] = []
        for item in records:
            raw = item.to_dict()
            rows.append({zh: raw[en] for en, zh in _EXCEL_COLUMNS})
        if not rows:
            rows = [{zh: "" for _, zh in _EXCEL_COLUMNS}]
        pd.DataFrame(rows).to_excel(path, index=False)
        return path
