from __future__ import annotations

from itertools import product
from typing import List, Set, Tuple

from .models import SearchPair, SearchRequest


class SearchPairManager:
    def __init__(self, convenience_logic: dict[str, list[str]]) -> None:
        self.convenience_logic = convenience_logic

    def _expand_city(self, city: str) -> List[str]:
        result = [city]
        result.extend(self.convenience_logic.get(city, []))
        # Preserve order while removing duplicates.
        seen: Set[str] = set()
        deduped: List[str] = []
        for item in result:
            if item not in seen:
                seen.add(item)
                deduped.append(item)
        return deduped

    def build_pairs(self, request: SearchRequest, enable_convenience: bool = True) -> List[SearchPair]:
        if enable_convenience:
            origins = self._expand_city(request.origin)
            destinations = self._expand_city(request.destination)
        else:
            origins = [request.origin]
            destinations = [request.destination]
        unique_pairs: Set[Tuple[str, str]] = set()
        pairs: List[SearchPair] = []
        for origin, destination in product(origins, destinations):
            if (origin, destination) in unique_pairs:
                continue
            unique_pairs.add((origin, destination))
            pairs.append(SearchPair(origin=origin, destination=destination))
        return pairs
