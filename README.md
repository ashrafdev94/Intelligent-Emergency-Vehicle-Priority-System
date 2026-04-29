# Intelligent Emergency Vehicle Priority System (IEVPS)

A complete hackathon-ready prototype for a real-time ambulance priority and green-corridor traffic system.

## Project Architecture

```text
ievps/
  backend/
    app/
      main.py              FastAPI app, REST APIs, WebSocket stream
      models.py            Pydantic response models
      simulation.py        Ambulance movement and realtime world state
      traffic.py           Signal-control and corridor logic
      utils.py             Haversine and route helpers
    requirements.txt
  frontend/
    index.html
    package.json
    vite.config.js
    src/
      App.jsx              Dashboard, map, WebSocket integration
      main.jsx
      styles.css
  sample_data/
    route.json             Ambulance route and intersections
```

## Demo Flow

1. Ambulance starts at City Ambulance Base and moves toward the hospital.
2. Traffic signals cycle normally while the ambulance is far away.
3. When the ambulance is within 500 meters of an intersection on its route:
   - Green Corridor becomes active.
   - Route-aligned signal turns GREEN.
   - Conflicting directions turn RED.
   - Nearby-vehicle alert appears on the dashboard.
4. ETA, baseline ETA, and time saved are updated live.
5. The dashboard theme toggle switches between light and dark mode and saves the preference locally.
6. Advanced mode shows AI-style route scoring, adaptive signal green-time recommendations, ambulance priority ranking, and a live incident timeline.

## Backend Setup

```bash
cd ievps/backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If you are using this prepared workspace, backend packages are also installed into `backend/.deps`. You can run without a virtual environment from PowerShell:

```powershell
cd ievps/backend
$env:PYTHONPATH = ".deps"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:

- REST health: `http://127.0.0.1:8000/api/health`
- Current state: `http://127.0.0.1:8000/api/state`
- Start simulation: `POST http://127.0.0.1:8000/api/simulation/start`
- Pause simulation: `POST http://127.0.0.1:8000/api/simulation/pause`
- Reset simulation: `POST http://127.0.0.1:8000/api/simulation/reset`
- Manual corridor override: `POST http://127.0.0.1:8000/api/simulation/override` with JSON `{ "enabled": true }`
- WebSocket: `ws://127.0.0.1:8000/ws`

## Frontend Setup

```bash
cd ievps/frontend
npm install
npm run dev
```

On Windows PowerShell, use `npm.cmd` if script execution policy blocks `npm`:

```powershell
cd ievps/frontend
npm.cmd install
npm.cmd run dev
```

Open `http://127.0.0.1:5173`.

## Hackathon Notes

- No Google Maps key is needed. The frontend uses Leaflet with OpenStreetMap tiles.
- No hardware is required. Ambulance GPS, traffic signals, traffic density, and nearby vehicles are simulated.
- The optional AI feature is implemented as a lightweight traffic-density simulation that can be replaced with OpenCV/YOLO later.
- Multiple ambulances are represented in the backend model, with priority sorting by severity and distance-to-hospital. The dashboard shows the active priority queue.
- Route optimization is simulated through three route options: direct green corridor, adaptive bypass, and signal holding pattern.
- The operator override button can force all corridor signals into preemption mode for demo and emergency-control scenarios.
