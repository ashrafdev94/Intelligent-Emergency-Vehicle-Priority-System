from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from app.traffic import ROUTE_CLEARANCE_RADIUS_M, apply_signal_control
from app.utils import haversine_m, interpolate, route_distance_m

ROUTE = [
    {"lat": 12.9328, "lng": 77.6222},  # Ambulance base, Koramangala
    {"lat": 12.9379, "lng": 77.6269},
    {"lat": 12.9408, "lng": 77.6297},
    {"lat": 12.9448, "lng": 77.6337},
    {"lat": 12.9495, "lng": 77.6377},
    {"lat": 12.9538, "lng": 77.6415},  # Hospital
]

HOSPITAL = ROUTE[-1]

INTERSECTIONS = [
    {
        "id": "SIG-101",
        "name": "Forum Junction",
        "location": {"lat": 12.9379, "lng": 77.6269},
        "route_order": 1,
    },
    {
        "id": "SIG-102",
        "name": "Sony World Signal",
        "location": {"lat": 12.9408, "lng": 77.6297},
        "route_order": 2,
    },
    {
        "id": "SIG-103",
        "name": "Domlur Link Signal",
        "location": {"lat": 12.9448, "lng": 77.6337},
        "route_order": 3,
    },
    {
        "id": "SIG-104",
        "name": "Indiranagar Approach",
        "location": {"lat": 12.9495, "lng": 77.6377},
        "route_order": 4,
    },
]

NEARBY_VEHICLES = [
    {"id": "CAR-22", "location": {"lat": 12.9385, "lng": 77.6271}},
    {"id": "BUS-14", "location": {"lat": 12.9414, "lng": 77.6302}},
    {"id": "AUTO-08", "location": {"lat": 12.9452, "lng": 77.6342}},
    {"id": "CAB-31", "location": {"lat": 12.9501, "lng": 77.6381}},
]


@dataclass
class SimulationEngine:
    tick: int = 0
    running: bool = True
    route_index: int = 0
    segment_progress: float = 0.0
    speed_kmph: float = 46.0
    severity: int = 5
    completed: bool = False
    manual_override: bool = False
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def reset_sync(self) -> None:
        self.tick = 0
        self.running = True
        self.route_index = 0
        self.segment_progress = 0.0
        self.speed_kmph = 46.0
        self.completed = False
        self.manual_override = False

    def _current_location(self) -> dict[str, float]:
        if self.completed or self.route_index >= len(ROUTE) - 1:
            return HOSPITAL
        return interpolate(
            ROUTE[self.route_index],
            ROUTE[self.route_index + 1],
            self.segment_progress,
        )

    def _advance(self) -> None:
        if not self.running or self.completed:
            return

        meters_per_tick = (self.speed_kmph * 1000 / 3600) * 1.0

        while meters_per_tick > 0 and not self.completed:
            start = ROUTE[self.route_index]
            end = ROUTE[self.route_index + 1]
            segment_length = haversine_m(start["lat"], start["lng"], end["lat"], end["lng"])
            remaining_on_segment = segment_length * (1 - self.segment_progress)

            if meters_per_tick >= remaining_on_segment:
                meters_per_tick -= remaining_on_segment
                self.route_index += 1
                self.segment_progress = 0.0
                if self.route_index >= len(ROUTE) - 1:
                    self.completed = True
                    self.running = False
            else:
                self.segment_progress += meters_per_tick / segment_length
                meters_per_tick = 0

    def _remaining_distance(self, location: dict[str, float]) -> float:
        if self.completed:
            return 0.0

        total = haversine_m(
            location["lat"],
            location["lng"],
            ROUTE[self.route_index + 1]["lat"],
            ROUTE[self.route_index + 1]["lng"],
        )
        total += route_distance_m(ROUTE[self.route_index + 1 :])
        return total

    def _priority_score(self, severity: int, remaining_distance_m: float, active: bool = True) -> int:
        distance_urgency = max(0, 45 - int(remaining_distance_m / 90))
        active_bonus = 14 if active else 0
        return min(160, severity * 22 + distance_urgency + active_bonus)

    def _route_options(self, remaining_distance_m: float, eta_seconds: int, network_load: str) -> list[dict[str, Any]]:
        direct_score = 94 if network_load != "HIGH" else 84
        bypass_eta = int(eta_seconds * (0.92 if network_load == "HIGH" else 1.12))
        bypass_distance = remaining_distance_m + (260 if network_load == "HIGH" else 520)
        bypass_score = 90 if network_load == "HIGH" else 76
        holding_score = 63 if self.manual_override else 58

        return [
            {
                "id": "ROUTE-A",
                "name": "Green Corridor A",
                "distance_m": round(remaining_distance_m, 1),
                "eta_seconds": eta_seconds,
                "congestion": network_load,
                "score": direct_score,
                "selected": network_load != "HIGH",
            },
            {
                "id": "ROUTE-B",
                "name": "Adaptive Bypass",
                "distance_m": round(bypass_distance, 1),
                "eta_seconds": bypass_eta,
                "congestion": "MEDIUM" if network_load == "HIGH" else "LOW",
                "score": bypass_score,
                "selected": network_load == "HIGH",
            },
            {
                "id": "ROUTE-C",
                "name": "Signal Holding Pattern",
                "distance_m": round(remaining_distance_m + 900, 1),
                "eta_seconds": int(eta_seconds * 1.28),
                "congestion": "LOW",
                "score": holding_score,
                "selected": False,
            },
        ]

    def _network_load(self, signals: list[dict]) -> str:
        weights = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}
        score = sum(weights.get(signal["density"], 1) for signal in signals) / max(1, len(signals))
        if score >= 2.45:
            return "HIGH"
        if score >= 1.65:
            return "MEDIUM"
        return "LOW"

    def _event_log(
        self,
        signals: list[dict],
        alerts: list[dict[str, Any]],
        corridor_active: bool,
        network_load: str,
    ) -> list[dict[str, Any]]:
        events = [
            {
                "tick": max(0, self.tick - 18),
                "level": "INFO",
                "title": "GPS lock confirmed",
                "detail": "AMB-01 telemetry streaming at one-second intervals.",
            }
        ]

        standby = [signal["id"] for signal in signals if signal["preemption_level"] == "STANDBY"]
        if standby:
            events.append(
                {
                    "tick": self.tick,
                    "level": "WARN",
                    "title": "Preemption standby",
                    "detail": f"{', '.join(standby)} armed for automatic corridor control.",
                }
            )

        if corridor_active:
            events.append(
                {
                    "tick": self.tick,
                    "level": "ACTION",
                    "title": "Green corridor committed",
                    "detail": "Route direction locked GREEN and cross traffic locked RED.",
                }
            )

        active_alerts = [alert["id"] for alert in alerts if alert["active"]]
        if active_alerts:
            events.append(
                {
                    "tick": self.tick,
                    "level": "ACTION",
                    "title": "Vehicle alerts broadcast",
                    "detail": f"Clear-lane notification sent to {', '.join(active_alerts)}.",
                }
            )

        if network_load == "HIGH":
            events.append(
                {
                    "tick": self.tick,
                    "level": "WARN",
                    "title": "High density detected",
                    "detail": "Adaptive route scoring is favoring lower-conflict options.",
                }
            )

        if self.manual_override:
            events.append(
                {
                    "tick": self.tick,
                    "level": "ACTION",
                    "title": "Manual override enabled",
                    "detail": "Operator has forced full route preemption for demonstration.",
                }
            )

        return events[-5:]

    def _vehicle_alerts(self, location: dict[str, float], corridor_active: bool) -> list[dict[str, Any]]:
        alerts = []
        for vehicle in NEARBY_VEHICLES:
            distance = haversine_m(
                location["lat"],
                location["lng"],
                vehicle["location"]["lat"],
                vehicle["location"]["lng"],
            )
            active = corridor_active and distance <= ROUTE_CLEARANCE_RADIUS_M
            alerts.append(
                {
                    **vehicle,
                    "message": "Ambulance Approaching - Clear Lane",
                    "distance_to_ambulance_m": round(distance, 1),
                    "active": active,
                }
            )
        return alerts

    def build_state_sync(self) -> dict[str, Any]:
        location = self._current_location()
        remaining_distance_m = self._remaining_distance(location)
        active_speed_mps = self.speed_kmph * 1000 / 3600
        baseline_speed_mps = 28 * 1000 / 3600
        eta_seconds = int(remaining_distance_m / active_speed_mps) if active_speed_mps else 0
        baseline_eta_seconds = int(remaining_distance_m / baseline_speed_mps)
        time_saved_seconds = max(0, baseline_eta_seconds - eta_seconds)
        priority_score = self._priority_score(self.severity, remaining_distance_m, self.running)

        signals, active_signal_ids, corridor_active = apply_signal_control(
            INTERSECTIONS,
            location,
            self.tick,
            manual_override=self.manual_override,
            priority_score=priority_score,
        )
        network_load = self._network_load(signals)
        alerts = self._vehicle_alerts(location, corridor_active)
        route_options = self._route_options(remaining_distance_m, eta_seconds, network_load)
        selected_route = next(route for route in route_options if route["selected"])
        route_efficiency_score = selected_route["score"]
        safety_message = (
            "All route conflicts locked; dispatch may proceed."
            if corridor_active
            else "Monitoring approach zones; preemption will arm inside 500m."
        )

        return {
            "tick": self.tick,
            "hospital": HOSPITAL,
            "route": ROUTE,
            "ambulances": [
                {
                    "id": "AMB-01",
                    "severity": self.severity,
                    "patient_type": "Cardiac emergency",
                    "location": location,
                    "speed_kmph": self.speed_kmph,
                    "route_index": self.route_index,
                    "progress": round(self.segment_progress, 3),
                    "distance_to_hospital_m": round(remaining_distance_m, 1),
                    "eta_seconds": eta_seconds,
                    "baseline_eta_seconds": baseline_eta_seconds,
                    "time_saved_seconds": time_saved_seconds,
                    "priority_score": priority_score,
                    "lane_command": "CLEAR RIGHT LANE" if corridor_active else "MONITORING",
                    "active": self.running,
                    "completed": self.completed,
                },
                {
                    "id": "AMB-02",
                    "severity": 3,
                    "patient_type": "Trauma standby",
                    "location": {"lat": 12.9328, "lng": 77.6228},
                    "speed_kmph": 34,
                    "route_index": 0,
                    "progress": 0,
                    "distance_to_hospital_m": round(route_distance_m(ROUTE) + 420, 1),
                    "eta_seconds": 360,
                    "baseline_eta_seconds": 510,
                    "time_saved_seconds": 0,
                    "priority_score": self._priority_score(3, route_distance_m(ROUTE) + 420, False),
                    "lane_command": "QUEUED",
                    "active": False,
                    "completed": False,
                },
            ],
            "signals": signals,
            "vehicle_alerts": alerts,
            "event_log": self._event_log(signals, alerts, corridor_active, network_load),
            "route_options": route_options,
            "metrics": {
                "corridor_active": corridor_active,
                "manual_override": self.manual_override,
                "active_signal_ids": active_signal_ids,
                "route_distance_m": round(route_distance_m(ROUTE), 1),
                "remaining_distance_m": round(remaining_distance_m, 1),
                "eta_seconds": eta_seconds,
                "baseline_eta_seconds": baseline_eta_seconds,
                "time_saved_seconds": time_saved_seconds,
                "priority_ambulance_id": "AMB-01",
                "recommended_route_name": selected_route["name"],
                "route_efficiency_score": route_efficiency_score,
                "network_load": network_load,
                "safety_message": safety_message,
            },
        }

    async def step(self) -> dict[str, Any]:
        async with self.lock:
            self.tick += 1
            self._advance()
            return self.build_state_sync()

    async def state(self) -> dict[str, Any]:
        async with self.lock:
            return self.build_state_sync()

    async def start(self) -> dict[str, Any]:
        async with self.lock:
            if self.completed:
                self.reset_sync()
            self.running = True
            return self.build_state_sync()

    async def pause(self) -> dict[str, Any]:
        async with self.lock:
            self.running = False
            return self.build_state_sync()

    async def reset(self) -> dict[str, Any]:
        async with self.lock:
            self.reset_sync()
            return self.build_state_sync()

    async def set_override(self, enabled: bool) -> dict[str, Any]:
        async with self.lock:
            self.manual_override = enabled
            return self.build_state_sync()
