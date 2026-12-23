"""SQLAlchemy ORM models for SMART CORRIDOR AI (all 10 core tables)."""
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from database.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    role = Column(String(32), nullable=False, default="operator")  # admin | operator | viewer
    password_hash = Column(String(256), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Junction(Base):
    __tablename__ = "junctions"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)  # J1, J2, J3
    name = Column(String(128), nullable=False)
    corridor_order = Column(Integer, nullable=False, default=1)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    normal_mode = Column(String(32), nullable=False, default="rl")  # rl | fixed
    current_phase = Column(String(32), nullable=False, default="PHASE_A")
    emergency_priority = Column(Boolean, default=False, nullable=False)
    network_status = Column(String(32), default="ONLINE", nullable=False)  # ONLINE | FALLBACK | OFFLINE
    last_heartbeat_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    signals = relationship("TrafficSignal", back_populates="junction", cascade="all, delete-orphan")
    emergency_events = relationship("EmergencyEvent", back_populates="junction")
    metrics = relationship("TrafficMetric", back_populates="junction")


class Ambulance(Base):
    __tablename__ = "ambulances"

    id = Column(Integer, primary_key=True, index=True)
    ambulance_code = Column(String(32), unique=True, nullable=False, index=True)
    vehicle_number = Column(String(32), nullable=False)
    priority_level = Column(Integer, default=1, nullable=False)  # 1 = critical, 2 = high, 3 = standard
    origin = Column(String(128), nullable=False, default="Silk Board")
    destination = Column(String(128), nullable=False, default="HSR Layout Hospital")
    current_lane = Column(String(32), nullable=False, default="NS_INBOUND")
    speed_kmh = Column(Float, default=0.0, nullable=False)
    eta_seconds = Column(Float, default=0.0, nullable=False)
    latitude = Column(Float, nullable=False, default=12.9177)
    longitude = Column(Float, nullable=False, default=77.6238)
    status = Column(String(32), nullable=False, default="ACTIVE", index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    events = relationship("EmergencyEvent", back_populates="ambulance")
    corridors = relationship("CorridorSession", back_populates="ambulance")


class SimulationSession(Base):
    __tablename__ = "simulation_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_key = Column(String(64), unique=True, nullable=False, index=True)
    backend_engine = Column(String(32), nullable=False, default="native")  # native | sumo
    control_policy = Column(String(32), nullable=False, default="rl_corridor")  # fixed | rl | rl_corridor
    speed_multiplier = Column(Float, default=1.0, nullable=False)
    status = Column(String(32), default="RUNNING", nullable=False, index=True)
    total_vehicles_served = Column(Integer, default=0, nullable=False)
    avg_wait_time_sec = Column(Float, default=0.0, nullable=False)
    ambulance_delay_saved_sec = Column(Float, default=0.0, nullable=False)
    replay_frames_json = Column(JSON, nullable=True)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)


class CorridorSession(Base):
    __tablename__ = "corridor_sessions"

    id = Column(Integer, primary_key=True, index=True)
    corridor_code = Column(String(64), unique=True, nullable=False, index=True)
    ambulance_id = Column(Integer, ForeignKey("ambulances.id", ondelete="SET NULL"), nullable=True)
    route_name = Column(String(128), nullable=False, default="Silk Board -> Agara -> HSR Layout")
    junction_sequence = Column(JSON, nullable=False, default=list)
    status = Column(String(32), nullable=False, default="ACTIVE", index=True)  # ACTIVE | COMPLETED | ABORTED
    eta_seconds = Column(Float, default=0.0, nullable=False)
    baseline_travel_sec = Column(Float, default=240.0, nullable=False)
    actual_travel_sec = Column(Float, default=0.0, nullable=False)
    delay_saved_sec = Column(Float, default=0.0, nullable=False)
    activated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    ambulance = relationship("Ambulance", back_populates="corridors")
    events = relationship("EmergencyEvent", back_populates="corridor_session")


class EmergencyEvent(Base):
    __tablename__ = "emergency_events"

    id = Column(Integer, primary_key=True, index=True)
    event_code = Column(String(64), unique=True, nullable=False, index=True)
    ambulance_id = Column(Integer, ForeignKey("ambulances.id", ondelete="SET NULL"), nullable=True)
    junction_id = Column(Integer, ForeignKey("junctions.id", ondelete="SET NULL"), nullable=True)
    corridor_session_id = Column(Integer, ForeignKey("corridor_sessions.id", ondelete="SET NULL"), nullable=True)
    detection_source = Column(String(32), nullable=False, default="cv_yolo")  # cv_yolo | cv_opencv | siren_fusion | sim
    lane = Column(String(32), nullable=False, default="NS_INBOUND")
    confidence = Column(Float, nullable=False, default=0.92)
    frames_confirmed = Column(Integer, nullable=False, default=3)
    siren_score = Column(Float, nullable=True)
    interrupt_state = Column(String(32), nullable=False, default="EMERGENCY_GREEN")
    status = Column(String(32), nullable=False, default="ACTIVE", index=True)
    details_json = Column(JSON, nullable=True)
    detected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    ambulance = relationship("Ambulance", back_populates="events")
    junction = relationship("Junction", back_populates="emergency_events")
    corridor_session = relationship("CorridorSession", back_populates="events")


class TrafficSignal(Base):
    __tablename__ = "traffic_signals"

    id = Column(Integer, primary_key=True, index=True)
    junction_id = Column(Integer, ForeignKey("junctions.id", ondelete="CASCADE"), nullable=False, index=True)
    phase = Column(String(32), nullable=False)  # PHASE_A | YELLOW | ALL_RED | PHASE_B | EMERGENCY_GREEN | SAFE_FIXED
    ns_light = Column(String(16), nullable=False, default="GREEN")
    ew_light = Column(String(16), nullable=False, default="RED")
    os_state = Column(String(64), nullable=False, default="NORMAL_RL")
    saved_context_phase = Column(String(32), nullable=True)
    reason = Column(String(256), nullable=True)
    changed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    junction = relationship("Junction", back_populates="signals")


class MqttLog(Base):
    __tablename__ = "mqtt_logs"

    id = Column(Integer, primary_key=True, index=True)
    topic = Column(String(128), nullable=False, index=True)
    direction = Column(String(16), nullable=False, default="PUB")  # PUB | SUB | LWT | SYS
    qos = Column(Integer, nullable=False, default=1)
    retained = Column(Boolean, default=False, nullable=False)
    sender_node = Column(String(64), nullable=False)
    payload_json = Column(JSON, nullable=False)
    status = Column(String(32), nullable=False, default="DELIVERED")  # DELIVERED | ACKED | REJECTED_STALE | DROPPED
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class TrafficMetric(Base):
    __tablename__ = "traffic_metrics"

    id = Column(Integer, primary_key=True, index=True)
    junction_id = Column(Integer, ForeignKey("junctions.id", ondelete="CASCADE"), nullable=True, index=True)
    policy_mode = Column(String(32), nullable=False, default="rl_corridor")
    avg_density = Column(Float, nullable=False, default=0.0)
    avg_wait_time_sec = Column(Float, nullable=False, default=0.0)
    queue_length = Column(Integer, nullable=False, default=0)
    throughput_vph = Column(Float, nullable=False, default=0.0)
    ambulance_travel_sec = Column(Float, nullable=True)
    delay_saved_sec = Column(Float, nullable=False, default=0.0)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    junction = relationship("Junction", back_populates="metrics")


class SystemAlert(Base):
    __tablename__ = "system_alerts"

    id = Column(Integer, primary_key=True, index=True)
    severity = Column(String(16), nullable=False, default="INFO", index=True)  # CRITICAL | WARNING | INFO
    category = Column(String(32), nullable=False, default="SYSTEM", index=True)  # EMERGENCY | NETWORK | SIGNAL | CV
    source = Column(String(64), nullable=False, default="controller")
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    acknowledged = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


Index("ix_emergency_events_junction_detected", EmergencyEvent.junction_id, EmergencyEvent.detected_at)
Index("ix_traffic_metrics_policy_recorded", TrafficMetric.policy_mode, TrafficMetric.recorded_at)
