"""Central Async Runtime coordinating Simulation, CV Detection, OS FSM, MQTT & WebSockets."""
import asyncio
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Set
import uuid
from fastapi import WebSocket

from ai_detection.detector import AmbulanceDetector
from backend.config import get_settings
from database.db import db_session
from database.init_db import init_database
from database.models import (
    Ambulance,
    CorridorSession,
    EmergencyEvent,
    Junction,
    MqttLog,
    SystemAlert,
    TrafficMetric,
    TrafficSignal,
)
from datasets.generate_demo_media import ensure_demo_media
from mqtt_network.corridor_network import CorridorMqttNetwork
from reinforcement_learning.rl_agent import RLSignalAgent
from signal_controller.priority_queue import EmergencyRequest
from traffic_simulation.corridor_sim import BengaluruCorridorSimulator


class ConnectionManager:
    """Manages connected dashboard WebSocket clients."""

    def __init__(self) -> None:
        self.active: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.active.discard(ws)

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        if not self.active:
            return
        msg = json.dumps(payload)
        dead: List[WebSocket] = []
        for ws in list(self.active):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.discard(ws)


class CorridorRuntime:
    """Singleton runtime orchestrating live simulation ticks, CV events, and DB persistence."""

    def __init__(self) -> None:
        self.settings = get_settings()
        init_database()
        ensure_demo_media()

        self.ws_manager = ConnectionManager()
        self.mqtt = CorridorMqttNetwork(
            mode=self.settings.MQTT_MODE,
            broker_host=self.settings.MQTT_BROKER_HOST,
            broker_port=self.settings.MQTT_BROKER_PORT,
            stale_ttl_sec=self.settings.MQTT_STALE_MESSAGE_TTL_SEC,
            heartbeat_interval_sec=self.settings.MQTT_HEARTBEAT_INTERVAL_SEC,
        )

        q_path = Path("reinforcement_learning/models/q_table.npy")
        self.rl_agent = RLSignalAgent(q_table_path=str(q_path) if q_path.exists() else None)
        self.simulator = BengaluruCorridorSimulator(mqtt_network=self.mqtt, rl_agent=self.rl_agent)
        self.detector = AmbulanceDetector(
            model_path=self.settings.YOLO_MODEL_PATH,
            backend=self.settings.CV_BACKEND,
            confidence_threshold=self.settings.CV_CONFIDENCE_THRESHOLD,
            confirm_n=self.settings.CV_CONFIRM_N,
            confirm_m=self.settings.CV_CONFIRM_M,
            enable_siren_fusion=self.settings.ENABLE_SIREN_FUSION,
        )

        self._loop_task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self._recorded_completed_ids: Set[str] = set()
        self._last_metric_flush = time.time()
        self.latest_cv_result: Optional[Dict[str, Any]] = None

    async def start_background_loop(self) -> None:
        if self._loop_task is not None and not self._loop_task.done():
            return
        self._stop_event.clear()
        self._loop_task = asyncio.create_task(self._run_loop())

    async def stop_background_loop(self) -> None:
        self._stop_event.set()
        if self._loop_task is not None:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass

    async def _run_loop(self) -> None:
        tick_sec = max(0.08, self.settings.SIM_TICK_MS / 1000.0)
        while not self._stop_event.is_set():
            try:
                self.simulator.step(tick_sec)
                self._sync_completed_to_db()
                snap = self.get_live_payload()
                await self.ws_manager.broadcast(snap)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self.simulator.log_activity("ERROR", f"Runtime tick error: {exc}")
            await asyncio.sleep(tick_sec)

    def get_live_payload(self) -> Dict[str, Any]:
        snap = self.simulator.snapshot(include_replay=True)
        snap["cv_status"] = {
            "engine": self.detector.engine_name,
            "confidence_threshold": self.detector.confidence_threshold,
            "confirm_n": self.detector.gate.n_required,
            "confirm_m": self.detector.gate.m_window,
            "enable_siren_fusion": self.detector.enable_siren_fusion,
            "latest_result": self.latest_cv_result,
        }
        return snap

    def trigger_cv_emergency(
        self,
        junction_code: str,
        lane: str,
        confidence: float,
        source: str,
        siren_score: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Inject a CV-confirmed ambulance into the live corridor & persist emergency event."""
        amb = self.simulator.dispatch_ambulance(axis="NS", priority_level=1, start_pos_m=95.0)
        amb.detected_by_cv = True
        amb.confidence = confidence

        eta_map = {"J1": 11.0, "J2": 42.0, "J3": 74.0}
        self.mqtt.publish_emergency_detected(
            ambulance_id=amb.vehicle_id,
            origin_junction=junction_code,
            lane=lane,
            confidence=confidence,
            eta_map=eta_map,
            route=["J1", "J2", "J3"],
            source=source,
        )
        self.mqtt.publish_preempt_command(
            target_junction=junction_code,
            ambulance_id=amb.vehicle_id,
            approach_direction="EW" if "EW" in lane else "NS",
            eta_seconds=eta_map.get(junction_code, 10.0),
            severity=1,
            sender_node="CV_CAMERA",
        )
        # Also trigger downstream J2 immediately for green corridor readiness
        if junction_code == "J1":
            self.mqtt.publish_preempt_command(
                target_junction="J2",
                ambulance_id=amb.vehicle_id,
                approach_direction="NS",
                eta_seconds=eta_map["J2"],
                severity=1,
                sender_node="J1",
            )

        self._persist_emergency_event(
            ambulance_code=amb.vehicle_id,
            junction_code=junction_code,
            lane=lane,
            confidence=confidence,
            source=source,
            siren_score=siren_score,
        )
        return {"ambulance_id": amb.vehicle_id, "junction_code": junction_code, "corridor_activated": True}

    def _persist_emergency_event(
        self,
        ambulance_code: str,
        junction_code: str,
        lane: str,
        confidence: float,
        source: str,
        siren_score: Optional[float] = None,
    ) -> None:
        try:
            with db_session() as db:
                j = db.query(Junction).filter(Junction.code == junction_code).first()
                amb = db.query(Ambulance).filter(Ambulance.ambulance_code == ambulance_code).first()
                if amb is None:
                    amb = Ambulance(
                        ambulance_code=ambulance_code,
                        vehicle_number=f"KA-01-EM-{ambulance_code[-3:]}",
                        priority_level=1,
                        current_lane=lane,
                        speed_kmh=58.0,
                        eta_seconds=74.0,
                    )
                    db.add(amb)
                    db.flush()

                corr = CorridorSession(
                    corridor_code=f"CORR-{ambulance_code}-{uuid.uuid4().hex[:6].upper()}",
                    ambulance_id=amb.id,
                    junction_sequence=["J1", "J2", "J3"],
                    status="ACTIVE",
                    eta_seconds=74.0,
                )
                db.add(corr)
                db.flush()

                ev = EmergencyEvent(
                    event_code=f"EVT-{uuid.uuid4().hex[:8].upper()}",
                    ambulance_id=amb.id,
                    junction_id=j.id if j else None,
                    corridor_session_id=corr.id,
                    detection_source=source,
                    lane=lane,
                    confidence=confidence,
                    frames_confirmed=self.detector.gate.n_required,
                    siren_score=siren_score,
                    interrupt_state="EMERGENCY_GREEN",
                    status="ACTIVE",
                )
                db.add(ev)
                db.add(
                    SystemAlert(
                        severity="CRITICAL",
                        category="EMERGENCY",
                        source=source,
                        title=f"Ambulance {ambulance_code} Confirmed at {junction_code}",
                        message=f"Lane {lane} | Confidence {confidence*100:.1f}% | Green Corridor Activated",
                    )
                )
        except Exception:
            pass

    def _sync_completed_to_db(self) -> None:
        # Flush newly completed ambulance runs and periodic traffic metrics to DB
        for comp in self.simulator.completed_ambulances:
            aid = f"{comp['ambulance_id']}@{comp['completed_at']}"
            if aid in self._recorded_completed_ids:
                continue
            self._recorded_completed_ids.add(aid)
            try:
                with db_session() as db:
                    amb = db.query(Ambulance).filter(Ambulance.ambulance_code == comp["ambulance_id"]).first()
                    if amb is None:
                        amb = Ambulance(
                            ambulance_code=comp["ambulance_id"],
                            vehicle_number=f"KA-01-EM-{comp['ambulance_id'][-3:]}",
                            priority_level=1,
                            status="COMPLETED",
                        )
                        db.add(amb)
                        db.flush()
                    else:
                        amb.status = "COMPLETED"

                    corr = (
                        db.query(CorridorSession)
                        .filter(CorridorSession.ambulance_id == amb.id, CorridorSession.status == "ACTIVE")
                        .first()
                    )
                    if corr is None:
                        corr = CorridorSession(
                            corridor_code=f"CORR-{comp['ambulance_id']}-{uuid.uuid4().hex[:5].upper()}",
                            ambulance_id=amb.id,
                            junction_sequence=["J1", "J2", "J3"],
                        )
                        db.add(corr)
                    corr.status = "COMPLETED"
                    corr.actual_travel_sec = comp["travel_time_sec"]
                    corr.baseline_travel_sec = comp["baseline_sec"]
                    corr.delay_saved_sec = comp["delay_saved_sec"]

                    if db.query(EmergencyEvent).filter(EmergencyEvent.ambulance_id == amb.id).count() == 0:
                        j1 = db.query(Junction).filter(Junction.code == "J1").first()
                        db.add(
                            EmergencyEvent(
                                event_code=f"EVT-{uuid.uuid4().hex[:8].upper()}",
                                ambulance_id=amb.id,
                                junction_id=j1.id if j1 else None,
                                corridor_session_id=corr.id,
                                detection_source="sim_corridor",
                                lane=f"{comp['axis']}_CORRIDOR",
                                confidence=0.95,
                                interrupt_state="RESTORED",
                                status="COMPLETED",
                            )
                        )
            except Exception:
                pass

        now = time.time()
        if (now - self._last_metric_flush) >= 12.0:
            self._last_metric_flush = now
            try:
                snap = self.simulator.snapshot()
                with db_session() as db:
                    db.add(
                        TrafficMetric(
                            policy_mode=snap["control_policy"],
                            avg_density=snap["kpis"]["avg_traffic_density"],
                            avg_wait_time_sec=snap["kpis"]["avg_wait_time_sec"],
                            queue_length=sum(
                                j["queue_metrics"]["ns_queue"] + j["queue_metrics"]["ew_queue"]
                                for j in snap["junctions"]
                            ),
                            throughput_vph=round(
                                snap["kpis"]["total_vehicles_served"] * (3600.0 / max(10.0, snap["sim_time"])), 1
                            ),
                            delay_saved_sec=snap["kpis"]["estimated_delay_saved_sec"],
                        )
                    )
            except Exception:
                pass


_runtime_instance: Optional[CorridorRuntime] = None


def get_runtime() -> CorridorRuntime:
    global _runtime_instance
    if _runtime_instance is None:
        _runtime_instance = CorridorRuntime()
    return _runtime_instance
