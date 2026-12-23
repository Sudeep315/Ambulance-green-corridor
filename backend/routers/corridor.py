"""Junction Control, Corridor, MQTT Fault Injection, Analytics, History & Health API router."""
import csv
import io
import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.runtime import get_runtime
from backend.schemas import FaultInjectionRequest, JunctionPhaseOverrideRequest
from database.db import get_db
from database.models import CorridorSession, EmergencyEvent, SystemAlert, TrafficMetric
from signal_controller.fsm import SignalPhase

router = APIRouter(prefix="/api", tags=["Corridor & Operations"])


@router.get("/health")
def health_check():
    rt = get_runtime()
    return {
        "status": "HEALTHY",
        "app": rt.settings.APP_NAME,
        "sim_status": rt.simulator.status,
        "cv_engine": rt.detector.engine_name,
        "mqtt_online": rt.mqtt.broker.online,
        "ws_clients": len(rt.ws_manager.active),
        "rl_policy": rt.rl_agent.policy_summary(),
    }


@router.get("/junctions")
def list_junctions():
    rt = get_runtime()
    return {"junctions": rt.simulator.snapshot()["junctions"]}


@router.post("/junctions/{junction_code}/override")
def override_junction_phase(junction_code: str, req: JunctionPhaseOverrideRequest):
    rt = get_runtime()
    ctrl = rt.simulator.controllers.get(junction_code)
    if ctrl is None:
        raise HTTPException(status_code=404, detail=f"Junction {junction_code} not found")
    target = SignalPhase.PHASE_A if req.phase == "PHASE_A" else SignalPhase.PHASE_B
    switched = ctrl.request_normal_phase_switch(target, reason=req.reason)
    rt.simulator.log_activity("JUNCTION_OVERRIDE", f"{junction_code} operator phase switch to {req.phase}: {switched}")
    return {"junction_code": junction_code, "requested": req.phase, "accepted": switched, "state": ctrl.snapshot()}


@router.post("/junctions/{junction_code}/preempt")
def manual_junction_preempt(junction_code: str):
    rt = get_runtime()
    if junction_code not in rt.simulator.controllers:
        raise HTTPException(status_code=404, detail=f"Junction {junction_code} not found")
    action = rt.trigger_cv_emergency(
        junction_code=junction_code,
        lane="NS_INBOUND_MANUAL",
        confidence=0.99,
        source="operator_manual",
    )
    return action


@router.get("/corridor/active")
def get_active_corridors():
    rt = get_runtime()
    snap = rt.simulator.snapshot()
    return {
        "corridors": snap["corridors"],
        "completed": snap["completed_ambulances"],
        "priority_queues": {j["junction_code"]: j["priority_queue"] for j in snap["junctions"]},
    }


@router.get("/network/status")
def get_network_status():
    return get_runtime().mqtt.status_snapshot()


@router.post("/network/fault/kill-broker")
def fault_kill_broker():
    rt = get_runtime()
    rt.mqtt.kill_broker(rt.simulator.controllers)
    rt.simulator.log_activity("NETWORK_FAULT", "MQTT broker killed -> all junctions engaged local Safe Timer fallback")
    return rt.mqtt.status_snapshot()


@router.post("/network/fault/restore-broker")
def fault_restore_broker():
    rt = get_runtime()
    rt.mqtt.restore_broker(rt.simulator.sim_time, rt.simulator.controllers)
    rt.simulator.log_activity("NETWORK_RESTORED", "MQTT broker restored -> junctions resumed coordinated RL + Green Corridor")
    return rt.mqtt.status_snapshot()


@router.post("/network/fault/kill-node")
def fault_kill_node(req: FaultInjectionRequest):
    if not req.junction_code:
        raise HTTPException(status_code=400, detail="junction_code is required")
    rt = get_runtime()
    lwt = rt.mqtt.kill_node(req.junction_code, rt.simulator.controllers)
    rt.simulator.log_activity("NODE_FAULT", f"{req.junction_code} disconnected unexpectedly -> LWT published & safe timer active")
    return {"lwt": lwt.to_dict() if lwt else None, "network": rt.mqtt.status_snapshot()}


@router.post("/network/fault/restore-node")
def fault_restore_node(req: FaultInjectionRequest):
    if not req.junction_code:
        raise HTTPException(status_code=400, detail="junction_code is required")
    rt = get_runtime()
    rt.mqtt.restore_node(req.junction_code, rt.simulator.sim_time, rt.simulator.controllers)
    rt.simulator.log_activity("NODE_RESTORED", f"{req.junction_code} reconnected to MQTT Green Corridor")
    return rt.mqtt.status_snapshot()


@router.get("/analytics/summary")
def analytics_summary(db: Session = Depends(get_db)):
    rt = get_runtime()
    bench_file = Path("reports/benchmark_results.json")
    benchmark_data = None
    if bench_file.exists():
        try:
            benchmark_data = json.loads(bench_file.read_text(encoding="utf-8"))
        except Exception:
            benchmark_data = None

    metrics = db.query(TrafficMetric).order_by(TrafficMetric.recorded_at.desc()).limit(40).all()
    return {
        "live_kpis": rt.simulator.snapshot()["kpis"],
        "benchmark": benchmark_data,
        "historical_metrics": [
            {
                "policy_mode": m.policy_mode,
                "avg_density": m.avg_density,
                "avg_wait_time_sec": m.avg_wait_time_sec,
                "queue_length": m.queue_length,
                "throughput_vph": m.throughput_vph,
                "ambulance_travel_sec": m.ambulance_travel_sec,
                "delay_saved_sec": m.delay_saved_sec,
                "recorded_at": m.recorded_at.isoformat() if m.recorded_at else None,
            }
            for m in metrics
        ],
    }


@router.get("/analytics/export")
def export_report(format: str = "csv", db: Session = Depends(get_db)):
    events = db.query(EmergencyEvent).order_by(EmergencyEvent.detected_at.desc()).limit(100).all()
    corridors = db.query(CorridorSession).order_by(CorridorSession.activated_at.desc()).limit(100).all()

    if format == "json":
        payload = {
            "emergency_events": [
                {
                    "event_code": e.event_code,
                    "lane": e.lane,
                    "source": e.detection_source,
                    "confidence": e.confidence,
                    "status": e.status,
                    "detected_at": e.detected_at.isoformat() if e.detected_at else None,
                }
                for e in events
            ],
            "corridor_sessions": [
                {
                    "corridor_code": c.corridor_code,
                    "route": c.route_name,
                    "status": c.status,
                    "baseline_travel_sec": c.baseline_travel_sec,
                    "actual_travel_sec": c.actual_travel_sec,
                    "delay_saved_sec": c.delay_saved_sec,
                }
                for c in corridors
            ],
        }
        return StreamingResponse(
            io.BytesIO(json.dumps(payload, indent=2).encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=smart_corridor_report.json"},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Event Code", "Source", "Lane", "Confidence", "Interrupt State", "Status", "Detected At"])
    for e in events:
        writer.writerow([
            e.event_code,
            e.detection_source,
            e.lane,
            e.confidence,
            e.interrupt_state,
            e.status,
            e.detected_at.isoformat() if e.detected_at else "",
        ])
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=smart_corridor_report.csv"},
    )


@router.get("/history/events")
def emergency_history(limit: int = 50, db: Session = Depends(get_db)):
    events = db.query(EmergencyEvent).order_by(EmergencyEvent.detected_at.desc()).limit(limit).all()
    corridors = db.query(CorridorSession).order_by(CorridorSession.activated_at.desc()).limit(limit).all()
    alerts = db.query(SystemAlert).order_by(SystemAlert.created_at.desc()).limit(limit).all()
    return {
        "events": [
            {
                "id": e.id,
                "event_code": e.event_code,
                "ambulance_code": e.ambulance.ambulance_code if e.ambulance else "AMB",
                "junction_code": e.junction.code if e.junction else "J1",
                "detection_source": e.detection_source,
                "lane": e.lane,
                "confidence": e.confidence,
                "siren_score": e.siren_score,
                "interrupt_state": e.interrupt_state,
                "status": e.status,
                "detected_at": e.detected_at.isoformat() if e.detected_at else None,
            }
            for e in events
        ],
        "corridors": [
            {
                "corridor_code": c.corridor_code,
                "route_name": c.route_name,
                "status": c.status,
                "baseline_travel_sec": c.baseline_travel_sec,
                "actual_travel_sec": c.actual_travel_sec,
                "delay_saved_sec": c.delay_saved_sec,
                "activated_at": c.activated_at.isoformat() if c.activated_at else None,
            }
            for c in corridors
        ],
        "alerts": [
            {
                "id": a.id,
                "severity": a.severity,
                "category": a.category,
                "source": a.source,
                "title": a.title,
                "message": a.message,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in alerts
        ],
    }
