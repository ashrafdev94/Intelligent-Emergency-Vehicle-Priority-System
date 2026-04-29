from __future__ import annotations

import math
from typing import Iterable

EARTH_RADIUS_M = 6_371_000


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in meters between two coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def route_distance_m(points: Iterable[dict[str, float]]) -> float:
    total = 0.0
    route = list(points)
    for index in range(len(route) - 1):
        current = route[index]
        nxt = route[index + 1]
        total += haversine_m(current["lat"], current["lng"], nxt["lat"], nxt["lng"])
    return total


def interpolate(a: dict[str, float], b: dict[str, float], ratio: float) -> dict[str, float]:
    ratio = max(0.0, min(1.0, ratio))
    return {
        "lat": a["lat"] + (b["lat"] - a["lat"]) * ratio,
        "lng": a["lng"] + (b["lng"] - a["lng"]) * ratio,
    }

