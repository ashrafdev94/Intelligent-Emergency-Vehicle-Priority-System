import { useEffect, useMemo, useRef, useState } from "react";
import { Circle, CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import {
  Activity,
  Bell,
  BrainCircuit,
  CirclePause,
  CirclePlay,
  Clock3,
  Gauge,
  GitBranch,
  HeartPulse,
  ListChecks,
  Moon,
  RadioTower,
  RefreshCw,
  Route,
  ShieldAlert,
  ShieldCheck,
  Siren,
  Sun,
  TrafficCone,
  Zap
} from "lucide-react";

const API_BASE = "http://127.0.0.1:8000";
const WS_URL = "ws://127.0.0.1:8000/ws";

const signalClass = {
  RED: "#ef4444",
  YELLOW: "#f59e0b",
  GREEN: "#22c55e"
};

function formatTime(seconds = 0) {
  const minutes = Math.floor(seconds / 60);
  const rem = seconds % 60;
  return `${minutes}m ${String(rem).padStart(2, "0")}s`;
}

function makeDivIcon(className, html, size = [36, 36]) {
  return L.divIcon({
    className,
    html,
    iconSize: size,
    iconAnchor: [size[0] / 2, size[1] / 2]
  });
}

function ambulanceIcon() {
  return makeDivIcon("ambulance-marker", "<span>+</span>");
}

function hospitalIcon() {
  return makeDivIcon("hospital-marker", "<span>H</span>", [34, 34]);
}

function signalIcon(signal) {
  const color = signalClass[signal.route_state] ?? "#94a3b8";
  return makeDivIcon(
    "signal-marker",
    `<span style="background:${color}"></span>`,
    [28, 28]
  );
}

function MapFollower({ center }) {
  const map = useMap();

  useEffect(() => {
    map.setView(center, map.getZoom(), { animate: true, duration: 0.35 });
  }, [center, map]);

  return null;
}

function useIevpsState() {
  const [state, setState] = useState(null);
  const [connection, setConnection] = useState("CONNECTING");
  const socketRef = useRef(null);

  useEffect(() => {
    let closedByEffect = false;

    fetch(`${API_BASE}/api/state`)
      .then((response) => response.json())
      .then(setState)
      .catch(() => setConnection("REST OFFLINE"));

    const connect = () => {
      const socket = new WebSocket(WS_URL);
      socketRef.current = socket;

      socket.onopen = () => setConnection("LIVE");
      socket.onmessage = (event) => setState(JSON.parse(event.data));
      socket.onerror = () => setConnection("RECONNECTING");
      socket.onclose = () => {
        if (!closedByEffect) {
          setConnection("RECONNECTING");
          window.setTimeout(connect, 1600);
        }
      };
    };

    connect();

    return () => {
      closedByEffect = true;
      socketRef.current?.close();
    };
  }, []);

  const sendAction = async (action) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ action }));
      return;
    }

    const isOverride = action === "override_on" || action === "override_off";
    const response = await fetch(
      `${API_BASE}/api/simulation/${isOverride ? "override" : action}`,
      {
        method: "POST",
        headers: isOverride ? { "Content-Type": "application/json" } : undefined,
        body: isOverride ? JSON.stringify({ enabled: action === "override_on" }) : undefined
      }
    );
    setState(await response.json());
  };

  return { state, connection, sendAction };
}

function useTheme() {
  const [theme, setTheme] = useState(() => {
    const savedTheme = window.localStorage.getItem("ievps-theme");
    if (savedTheme === "dark" || savedTheme === "light") {
      return savedTheme;
    }

    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });

  useEffect(() => {
    window.localStorage.setItem("ievps-theme", theme);
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const toggleTheme = () => {
    setTheme((currentTheme) => (currentTheme === "dark" ? "light" : "dark"));
  };

  return { theme, toggleTheme };
}

function Stat({ icon: Icon, label, value, tone }) {
  return (
    <div className={`stat ${tone ?? ""}`}>
      <Icon size={18} />
      <div>
        <span>{label}</span>
        <strong>{value}</strong>
      </div>
    </div>
  );
}

function SignalList({ signals }) {
  return (
    <section className="panel signal-panel">
      <div className="panel-title">
        <TrafficCone size={18} />
        <h2>Smart Signals</h2>
      </div>
      <div className="signal-list">
        {signals.map((signal) => (
          <article className={signal.corridor_controlled ? "signal-row controlled" : "signal-row"} key={signal.id}>
            <div className="signal-lamps" aria-label={`${signal.name} route signal is ${signal.route_state}`}>
              <span className={signal.route_state === "RED" ? "lit red" : "red"} />
              <span className={signal.route_state === "YELLOW" ? "lit yellow" : "yellow"} />
              <span className={signal.route_state === "GREEN" ? "lit green" : "green"} />
            </div>
            <div className="signal-copy">
              <strong>{signal.name}</strong>
              <span>{signal.id} / {Math.round(signal.distance_to_ambulance_m)}m / {signal.density} density</span>
            </div>
            <div className="signal-state">
              <b>{signal.route_state}</b>
              <small>{signal.preemption_level} / {signal.recommended_green_seconds}s</small>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function AlertStack({ alerts }) {
  const activeAlerts = alerts.filter((alert) => alert.active);

  return (
    <section className="panel alert-panel">
      <div className="panel-title">
        <Bell size={18} />
        <h2>Vehicle Awareness</h2>
      </div>
      {activeAlerts.length === 0 ? (
        <p className="quiet">Nearby vehicles are monitoring the priority channel.</p>
      ) : (
        <div className="alert-list">
          {activeAlerts.map((alert) => (
            <div className="alert-card" key={alert.id}>
              <ShieldAlert size={18} />
              <div>
                <strong>{alert.message}</strong>
                <span>{alert.id} / {Math.round(alert.distance_to_ambulance_m)}m away</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function PriorityQueue({ ambulances, priorityId }) {
  const orderedAmbulances = [...ambulances].sort((a, b) => b.priority_score - a.priority_score);

  return (
    <section className="panel queue-panel">
      <div className="panel-title">
        <RadioTower size={18} />
        <h2>Priority Queue</h2>
      </div>
      <div className="queue-list">
        {orderedAmbulances.map((unit, index) => (
          <article className={unit.id === priorityId ? "queue-row selected" : "queue-row"} key={unit.id}>
            <span className="queue-rank">{index + 1}</span>
            <div>
              <strong>{unit.id}</strong>
              <small>{unit.patient_type} / {unit.lane_command}</small>
            </div>
            <b>{unit.priority_score}</b>
          </article>
        ))}
      </div>
    </section>
  );
}

function RouteIntelligence({ routeOptions, metrics }) {
  return (
    <section className="panel route-panel">
      <div className="panel-title">
        <BrainCircuit size={18} />
        <h2>AI Route Intelligence</h2>
      </div>
      <div className="route-summary">
        <GitBranch size={18} />
        <div>
          <strong>{metrics.recommended_route_name}</strong>
          <span>{metrics.route_efficiency_score}% route confidence / {metrics.network_load} network load</span>
        </div>
      </div>
      <div className="route-options">
        {routeOptions.map((option) => (
          <article className={option.selected ? "route-option selected" : "route-option"} key={option.id}>
            <div>
              <strong>{option.name}</strong>
              <span>{Math.round(option.distance_m)}m / {formatTime(option.eta_seconds)} / {option.congestion}</span>
            </div>
            <b>{option.score}</b>
          </article>
        ))}
      </div>
    </section>
  );
}

function EventTimeline({ events }) {
  return (
    <section className="panel timeline-panel">
      <div className="panel-title">
        <ListChecks size={18} />
        <h2>Incident Timeline</h2>
      </div>
      <div className="timeline-list">
        {events.map((event, index) => (
          <article className={`timeline-item ${event.level.toLowerCase()}`} key={`${event.tick}-${event.title}-${index}`}>
            <span>{event.tick}s</span>
            <div>
              <strong>{event.title}</strong>
              <small>{event.detail}</small>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function DashboardMap({ state, theme }) {
  const ambulance = state.ambulances.find((item) => item.id === state.metrics.priority_ambulance_id);
  const routePositions = state.route.map((point) => [point.lat, point.lng]);
  const center = [ambulance.location.lat, ambulance.location.lng];
  const vehicleAlertColor = theme === "dark" ? "#fb923c" : "#f97316";
  const vehicleMutedColor = theme === "dark" ? "#8090a6" : "#64748b";

  return (
    <MapContainer center={center} zoom={15} scrollWheelZoom className="map">
      <MapFollower center={center} />
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      <Polyline positions={routePositions} pathOptions={{ color: "#2563eb", weight: 6, opacity: 0.75 }} />
      <Polyline positions={routePositions.slice(ambulance.route_index)} pathOptions={{ color: "#22c55e", weight: 8, opacity: 0.65 }} />

      <Marker position={[ambulance.location.lat, ambulance.location.lng]} icon={ambulanceIcon()}>
        <Popup>
          <strong>{ambulance.id}</strong>
          <br />
          ETA {formatTime(ambulance.eta_seconds)}
        </Popup>
      </Marker>

      <Circle
        center={[ambulance.location.lat, ambulance.location.lng]}
        radius={500}
        pathOptions={{ color: "#22c55e", fillColor: "#22c55e", fillOpacity: 0.08, weight: 2 }}
      />

      <Marker position={[state.hospital.lat, state.hospital.lng]} icon={hospitalIcon()}>
        <Popup>CityCare Hospital</Popup>
      </Marker>

      {state.signals.map((signal) => (
        <Marker
          key={signal.id}
          position={[signal.location.lat, signal.location.lng]}
          icon={signalIcon(signal)}
        >
          <Popup>
            <strong>{signal.name}</strong>
            <br />
            Route {signal.route_state}, cross {signal.cross_state}
          </Popup>
        </Marker>
      ))}

      {state.vehicle_alerts.map((vehicle) => (
        <CircleMarker
          key={vehicle.id}
          center={[vehicle.location.lat, vehicle.location.lng]}
          radius={8}
          pathOptions={{
            color: vehicle.active ? vehicleAlertColor : vehicleMutedColor,
            fillColor: vehicle.active ? vehicleAlertColor : vehicleMutedColor,
            fillOpacity: 0.85
          }}
        >
          <Popup>{vehicle.id}: {vehicle.active ? vehicle.message : "Monitoring"}</Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}

export default function App() {
  const { state, connection, sendAction } = useIevpsState();
  const { theme, toggleTheme } = useTheme();

  const ambulance = useMemo(() => {
    if (!state) return null;
    return state.ambulances.find((item) => item.id === state.metrics.priority_ambulance_id);
  }, [state]);

  if (!state || !ambulance) {
    return (
      <main className="loading-screen">
        <Siren size={38} />
        <strong>Connecting IEVPS dashboard</strong>
        <span>Start the FastAPI backend on port 8000.</span>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark"><Siren size={24} /></div>
          <div>
            <h1>IEVPS Command</h1>
            <span>Intelligent Emergency Vehicle Priority System</span>
          </div>
        </div>

        <div className="status-cluster">
          <div className={`connection ${connection === "LIVE" ? "online" : "offline"}`}>
            <span />
            {connection}
          </div>
          <button
            type="button"
            className="theme-toggle"
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            aria-pressed={theme === "dark"}
            onClick={toggleTheme}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <button
            type="button"
            className={state.metrics.manual_override ? "override-toggle active" : "override-toggle"}
            title={state.metrics.manual_override ? "Disable manual corridor override" : "Force full green corridor"}
            aria-label={state.metrics.manual_override ? "Disable manual corridor override" : "Force full green corridor"}
            aria-pressed={state.metrics.manual_override}
            onClick={() => sendAction(state.metrics.manual_override ? "override_off" : "override_on")}
          >
            <Zap size={18} />
          </button>
          <button type="button" title="Start simulation" onClick={() => sendAction("start")}>
            <CirclePlay size={18} />
          </button>
          <button type="button" title="Pause simulation" onClick={() => sendAction("pause")}>
            <CirclePause size={18} />
          </button>
          <button type="button" title="Reset simulation" onClick={() => sendAction("reset")}>
            <RefreshCw size={18} />
          </button>
        </div>
      </header>

      <section className="hero-strip">
        <div className={state.metrics.corridor_active ? "corridor-banner active" : "corridor-banner"}>
          <Activity size={22} />
          <div>
            <strong>{state.metrics.corridor_active ? "Green Corridor Active" : "Normal Signal Cycle"}</strong>
            <span>
              {state.metrics.corridor_active
                ? `${state.metrics.active_signal_ids.join(", ")} clearing the route`
                : "Signals will prioritize the ambulance inside 500m"}
            </span>
          </div>
        </div>

        <div className="stats-grid">
          <Stat icon={Clock3} label="Priority ETA" value={formatTime(state.metrics.eta_seconds)} tone="blue" />
          <Stat icon={Gauge} label="Baseline ETA" value={formatTime(state.metrics.baseline_eta_seconds)} />
          <Stat icon={HeartPulse} label="Time Saved" value={formatTime(state.metrics.time_saved_seconds)} tone="green" />
          <Stat icon={Route} label="Route Score" value={`${state.metrics.route_efficiency_score}%`} />
          <Stat icon={ShieldCheck} label="Network Load" value={state.metrics.network_load} />
        </div>
      </section>

      <section className="workspace">
        <div className="map-panel">
          <DashboardMap state={state} theme={theme} />
        </div>

        <aside className="side-rail">
          <section className="panel ambulance-panel">
            <div className="panel-title">
              <Siren size={18} />
              <h2>Priority Ambulance</h2>
            </div>
            <div className="ambulance-id">
              <strong>{ambulance.id}</strong>
              <span>Severity {ambulance.severity}</span>
            </div>
            <div className="progress-track">
              <span style={{ width: `${Math.min(100, ((state.metrics.route_distance_m - state.metrics.remaining_distance_m) / state.metrics.route_distance_m) * 100)}%` }} />
            </div>
            <dl className="detail-grid">
              <div><dt>Speed</dt><dd>{ambulance.speed_kmph} km/h</dd></div>
              <div><dt>Distance</dt><dd>{Math.round(ambulance.distance_to_hospital_m)}m</dd></div>
              <div><dt>Segment</dt><dd>{ambulance.route_index + 1}/{state.route.length - 1}</dd></div>
              <div><dt>Status</dt><dd>{ambulance.completed ? "Arrived" : ambulance.active ? "Moving" : "Paused"}</dd></div>
            </dl>
          </section>

          <RouteIntelligence routeOptions={state.route_options} metrics={state.metrics} />
          <PriorityQueue ambulances={state.ambulances} priorityId={state.metrics.priority_ambulance_id} />
          <SignalList signals={state.signals} />
          <AlertStack alerts={state.vehicle_alerts} />
          <EventTimeline events={state.event_log} />
        </aside>
      </section>
    </main>
  );
}
