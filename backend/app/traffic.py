from __future__ import annotations

from app.utils import haversine_m

TRIGGER_RADIUS_M = 500
ROUTE_CLEARANCE_RADIUS_M = 260

NORMAL_PHASES = [
    ("route", 18),
    ("yellow_to_cross", 4),
    ("cross", 18),
    ("yellow_to_route", 4),
]


def density_for_signal(signal_id: str, tick: int) -> str:
    """Lightweight traffic-density simulation, replaceable by OpenCV/YOLO later."""
    seed = sum(ord(char) for char in signal_id)
    value = (tick // 12 + seed) % 9
    if value in (0, 1, 2, 3):
        return "LOW"
    if value in (4, 5, 6):
        return "MEDIUM"
    return "HIGH"


def normal_signal_state(tick: int, offset: int = 0) -> tuple[str, str, int]:
    cycle_length = sum(duration for _, duration in NORMAL_PHASES)
    phase_tick = (tick + offset) % cycle_length

    elapsed = 0
    for phase, duration in NORMAL_PHASES:
        if phase_tick < elapsed + duration:
            remaining = elapsed + duration - phase_tick
            if phase == "route":
                return "GREEN", "RED", remaining
            if phase == "yellow_to_cross":
                return "YELLOW", "RED", remaining
            if phase == "cross":
                return "RED", "GREEN", remaining
            return "RED", "YELLOW", remaining
        elapsed += duration

    return "RED", "RED", 1


def adaptive_green_seconds(density: str, priority_score: int) -> int:
    base_by_density = {
        "LOW": 24,
        "MEDIUM": 32,
        "HIGH": 42,
    }
    priority_bonus = 8 if priority_score >= 120 else 4 if priority_score >= 90 else 0
    return base_by_density.get(density, 28) + priority_bonus


def preemption_level(distance_m: float, manual_override: bool) -> str:
    if manual_override or distance_m <= TRIGGER_RADIUS_M:
        return "CLEAR"
    if distance_m <= TRIGGER_RADIUS_M * 1.6:
        return "STANDBY"
    return "NONE"


def apply_signal_control(
    intersections: list[dict],
    ambulance_location: dict[str, float],
    tick: int,
    manual_override: bool = False,
    priority_score: int = 100,
) -> tuple[list[dict], list[str], bool]:
    controlled_ids: list[str] = []
    signals: list[dict] = []

    for index, intersection in enumerate(intersections):
        distance = haversine_m(
            ambulance_location["lat"],
            ambulance_location["lng"],
            intersection["location"]["lat"],
            intersection["location"]["lng"],
        )
        density = density_for_signal(intersection["id"], tick)
        level = preemption_level(distance, manual_override)
        should_clear = level == "CLEAR"
        recommended_green = adaptive_green_seconds(density, priority_score)

        if should_clear:
            controlled_ids.append(intersection["id"])
            route_state = "GREEN"
            cross_state = "RED"
            seconds_until_change = recommended_green
        else:
            route_state, cross_state, seconds_until_change = normal_signal_state(
                tick=tick,
                offset=index * 7,
            )

        if should_clear:
            clearance_score = 100
        elif level == "STANDBY":
            clearance_score = max(35, int(100 - (distance / (TRIGGER_RADIUS_M * 1.6)) * 70))
        else:
            clearance_score = 0

        signals.append(
            {
                **intersection,
                "route_state": route_state,
                "cross_state": cross_state,
                "density": density,
                "seconds_until_change": seconds_until_change,
                "recommended_green_seconds": recommended_green,
                "distance_to_ambulance_m": round(distance, 1),
                "corridor_controlled": should_clear,
                "preemption_level": level,
                "conflict_lock": should_clear,
                "clearance_score": clearance_score,
            }
        )

    return signals, controlled_ids, bool(controlled_ids)
