from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional


@dataclass(frozen=True)
class SearchRequest:
    origin: str
    destination: str
    date: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None


@dataclass(frozen=True)
class SearchPair:
    origin: str
    destination: str


@dataclass
class FlightRecord:
    origin_city: str
    destination_city: str
    flight_date: str
    departure_time: str
    arrival_time: str
    departure_airport: str
    arrival_airport: str
    min_price: str
    airline: str
    flight_number: str
    aircraft_model: str
    is_codeshare: bool

    def to_dict(self) -> dict:
        data = asdict(self)
        data["is_codeshare"] = "是" if self.is_codeshare else "否"
        return data
