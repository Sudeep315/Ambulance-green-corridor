"""Main FastAPI Application entrypoint for SMART CORRIDOR AI."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings
from backend.routers import auth, corridor, detection, simulation
from backend.runtime import get_runtime

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    rt = get_runtime()
    await rt.start_background_loop()
    try:
        yield
    finally:
        await rt.stop_background_loop()


app = FastAPI(
    title="SMART CORRIDOR AI",
    description="Intelligent Ambulance Green Corridor and Emergency Traffic Management System (Bengaluru Silk Board - HSR)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(simulation.router)
app.include_router(detection.router)
app.include_router(corridor.router)


@app.get("/")
def root():
    return {
        "name": "SMART CORRIDOR AI",
        "corridor": "Bengaluru Silk Board -> Agara -> HSR Layout",
        "docs": "/docs",
        "websocket": "/ws/live",
    }


@app.websocket("/ws/live")
async def websocket_live(ws: WebSocket):
    rt = get_runtime()
    await rt.ws_manager.connect(ws)
    try:
        await ws.send_json(rt.get_live_payload())
        while True:
            # Keep connection alive; handle optional client ping/commands
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text("pong")
    except WebSocketDisconnect:
        rt.ws_manager.disconnect(ws)
    except Exception:
        rt.ws_manager.disconnect(ws)
