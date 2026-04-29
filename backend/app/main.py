from __future__ import annotations

import asyncio
from contextlib import suppress

from fastapi import Body, FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.models import WorldState
from app.simulation import SimulationEngine

app = FastAPI(title="IEVPS Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = SimulationEngine()
clients: set[WebSocket] = set()
broadcast_task: asyncio.Task | None = None


async def broadcast_loop() -> None:
    while True:
        state = await engine.step()
        disconnected: list[WebSocket] = []

        for websocket in clients:
            try:
                await websocket.send_json(state)
            except RuntimeError:
                disconnected.append(websocket)

        for websocket in disconnected:
            clients.discard(websocket)

        await asyncio.sleep(1)


@app.on_event("startup")
async def startup() -> None:
    global broadcast_task
    broadcast_task = asyncio.create_task(broadcast_loop())


@app.on_event("shutdown")
async def shutdown() -> None:
    if broadcast_task:
        broadcast_task.cancel()
        with suppress(asyncio.CancelledError):
            await broadcast_task


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "ievps-backend"}


@app.get("/api/state", response_model=WorldState)
async def get_state() -> dict:
    return await engine.state()


@app.post("/api/simulation/start", response_model=WorldState)
async def start_simulation() -> dict:
    return await engine.start()


@app.post("/api/simulation/pause", response_model=WorldState)
async def pause_simulation() -> dict:
    return await engine.pause()


@app.post("/api/simulation/reset", response_model=WorldState)
async def reset_simulation() -> dict:
    return await engine.reset()


@app.post("/api/simulation/override", response_model=WorldState)
async def set_manual_override(enabled: bool = Body(embed=True)) -> dict:
    return await engine.set_override(enabled)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    clients.add(websocket)
    await websocket.send_json(await engine.state())

    try:
        while True:
            message = await websocket.receive_json()
            action = message.get("action")
            if action == "start":
                await websocket.send_json(await engine.start())
            elif action == "pause":
                await websocket.send_json(await engine.pause())
            elif action == "reset":
                await websocket.send_json(await engine.reset())
            elif action == "override_on":
                await websocket.send_json(await engine.set_override(True))
            elif action == "override_off":
                await websocket.send_json(await engine.set_override(False))
    except WebSocketDisconnect:
        clients.discard(websocket)
