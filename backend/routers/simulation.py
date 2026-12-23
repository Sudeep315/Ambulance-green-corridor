"""Simulation Control & Replay API router."""
from fastapi import APIRouter
from backend.runtime import get_runtime
from backend.schemas import DispatchAmbulanceRequest, SimulationConfigRequest

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


@router.get("/state")
def get_simulation_state():
    return get_runtime().get_live_payload()


@router.post("/start")
def start_simulation():
    rt = get_runtime()
    rt.simulator.start()
    return {"status": rt.simulator.status, "sim_time": round(rt.simulator.sim_time, 1)}


@router.post("/pause")
def pause_simulation():
    rt = get_runtime()
    rt.simulator.pause()
    return {"status": rt.simulator.status, "sim_time": round(rt.simulator.sim_time, 1)}


@router.post("/stop")
def stop_simulation():
    rt = get_runtime()
    rt.simulator.stop()
    return {"status": rt.simulator.status, "sim_time": round(rt.simulator.sim_time, 1)}


@router.post("/reset")
def reset_simulation():
    rt = get_runtime()
    rt.simulator.reset()
    return {"status": rt.simulator.status, "sim_time": round(rt.simulator.sim_time, 1)}


@router.post("/config")
def configure_simulation(cfg: SimulationConfigRequest):
    rt = get_runtime()
    if cfg.speed_multiplier is not None:
        rt.simulator.speed_multiplier = cfg.speed_multiplier
    if cfg.traffic_density_level is not None:
        rt.simulator.traffic_density_level = cfg.traffic_density_level
    if cfg.control_policy is not None:
        rt.simulator.set_policy(cfg.control_policy)
    return {
        "speed_multiplier": rt.simulator.speed_multiplier,
        "traffic_density_level": rt.simulator.traffic_density_level,
        "control_policy": rt.simulator.control_policy,
    }


@router.post("/dispatch-ambulance")
def dispatch_ambulance(req: DispatchAmbulanceRequest):
    rt = get_runtime()
    amb = rt.simulator.dispatch_ambulance(
        axis=req.axis,
        junction_code=req.junction_code,
        priority_level=req.priority_level,
    )
    return {
        "ambulance_id": amb.vehicle_id,
        "axis": amb.axis,
        "priority_level": amb.priority_level,
        "junction_code": amb.junction_code,
    }


@router.post("/dispatch-conflict")
def dispatch_conflict_scenario():
    rt = get_runtime()
    ambulances = rt.simulator.dispatch_conflicting_scenario()
    return {
        "dispatched": [
            {"ambulance_id": a.vehicle_id, "axis": a.axis, "priority_level": a.priority_level}
            for a in ambulances
        ]
    }


@router.get("/replay")
def get_replay_frames(limit: int = 120):
    rt = get_runtime()
    frames = rt.simulator.replay_frames[-limit:]
    return {"count": len(frames), "frames": frames}
