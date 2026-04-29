from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

SignalColor = Literal["RED", "YELLOW", "GREEN"]
DensityLevel = Literal["LOW", "MEDIUM", "HIGH"]
PreemptionLevel = Literal["NONE", "STANDBY", "CLEAR"]


class Coordinate(BaseModel):
    lat: float
    lng: float


class Ambulance(BaseModel):
    id: str
    severity: int
    patient_type: str
    location: Coordinate
    speed_kmph: float
    route_index: int
    progress: float
    distance_to_hospital_m: float
    eta_seconds: int
    baseline_eta_seconds: int
    time_saved_seconds: int
    priority_score: int
    lane_command: str
    active: bool
    completed: bool


class TrafficSignal(BaseModel):
    id: str
    name: str
    location: Coordinate
    route_order: int
    route_state: SignalColor
    cross_state: SignalColor
    density: DensityLevel
    seconds_until_change: int
    recommended_green_seconds: int
    distance_to_ambulance_m: float | None = None
    corridor_controlled: bool
    preemption_level: PreemptionLevel
    conflict_lock: bool
    clearance_score: int


class VehicleAlert(BaseModel):
    id: str
    location: Coordinate
    message: str
    distance_to_ambulance_m: float
    active: bool


class Metrics(BaseModel):
    corridor_active: bool
    manual_override: bool
    active_signal_ids: list[str]
    route_distance_m: float
    remaining_distance_m: float
    eta_seconds: int
    baseline_eta_seconds: int
    time_saved_seconds: int
    priority_ambulance_id: str
    recommended_route_name: str
    route_efficiency_score: int
    network_load: DensityLevel
    safety_message: str


class EventLogItem(BaseModel):
    tick: int
    level: Literal["INFO", "WARN", "ACTION"]
    title: str
    detail: str


class RouteOption(BaseModel):
    id: str
    name: str
    distance_m: float
    eta_seconds: int
    congestion: DensityLevel
    score: int
    selected: bool


class WorldState(BaseModel):
    tick: int
    hospital: Coordinate
    route: list[Coordinate]
    ambulances: list[Ambulance]
    signals: list[TrafficSignal]
    vehicle_alerts: list[VehicleAlert]
    event_log: list[EventLogItem]
    route_options: list[RouteOption]
    metrics: Metrics
