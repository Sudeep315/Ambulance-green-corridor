"""Database initialization and Bengaluru corridor seed data."""
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.auth import hash_password
from database.db import Base, engine, SessionLocal
from database.models import (
    Junction,
    SystemAlert,
    TrafficMetric,
    TrafficSignal,
    User,
)


DEFAULT_JUNCTIONS = [
    {
        "code": "J1",
        "name": "Silk Board Junction",
        "corridor_order": 1,
        "latitude": 12.9177,
        "longitude": 77.6238,
        "normal_mode": "rl",
        "current_phase": "PHASE_A",
    },
    {
        "code": "J2",
        "name": "Agara Flyover / Intermediate",
        "corridor_order": 2,
        "latitude": 12.9225,
        "longitude": 77.6380,
        "normal_mode": "rl",
        "current_phase": "PHASE_A",
    },
    {
        "code": "J3",
        "name": "HSR Layout 27th Main",
        "corridor_order": 3,
        "latitude": 12.9121,
        "longitude": 77.6446,
        "normal_mode": "rl",
        "current_phase": "PHASE_B",
    },
]


def init_database(db: Session | None = None) -> None:
    """Create all tables and populate idempotent initial seed data."""
    Base.metadata.create_all(bind=engine)
    owns_session = db is None
    if db is None:
        db = SessionLocal()

    try:
        # 1. Default users
        if not db.query(User).filter(User.username == "admin").first():
            db.add(
                User(
                    username="admin",
                    email="admin@smartcorridor.ai",
                    full_name="Bengaluru Traffic Command Admin",
                    role="admin",
                    password_hash=hash_password("admin123"),
                )
            )
        if not db.query(User).filter(User.username == "operator").first():
            db.add(
                User(
                    username="operator",
                    email="operator@smartcorridor.ai",
                    full_name="Emergency Dispatch Operator",
                    role="operator",
                    password_hash=hash_password("operator123"),
                )
            )

        # 2. Junctions
        for j_data in DEFAULT_JUNCTIONS:
            existing = db.query(Junction).filter(Junction.code == j_data["code"]).first()
            if not existing:
                j = Junction(**j_data, last_heartbeat_at=datetime.now(timezone.utc))
                db.add(j)
                db.flush()
                db.add(
                    TrafficSignal(
                        junction_id=j.id,
                        phase=j_data["current_phase"],
                        ns_light="GREEN" if j_data["current_phase"] == "PHASE_A" else "RED",
                        ew_light="RED" if j_data["current_phase"] == "PHASE_A" else "GREEN",
                        os_state="NORMAL_RL",
                        reason="Initial junction bootstrap",
                    )
                )

        # 3. Initial alert
        if db.query(SystemAlert).count() == 0:
            db.add(
                SystemAlert(
                    severity="INFO",
                    category="SYSTEM",
                    source="bootstrap",
                    title="Smart Corridor AI Command Centre Online",
                    message="Silk Board -> Agara -> HSR Layout corridor initialized with RL + OS Interrupt preemption.",
                )
            )

        # 4. Baseline comparison metrics if empty
        if db.query(TrafficMetric).count() == 0:
            db.add_all(
                [
                    TrafficMetric(
                        policy_mode="fixed_time",
                        avg_density=0.74,
                        avg_wait_time_sec=68.4,
                        queue_length=24,
                        throughput_vph=1420.0,
                        ambulance_travel_sec=242.0,
                        delay_saved_sec=0.0,
                    ),
                    TrafficMetric(
                        policy_mode="rl_only",
                        avg_density=0.61,
                        avg_wait_time_sec=44.2,
                        queue_length=15,
                        throughput_vph=1780.0,
                        ambulance_travel_sec=162.0,
                        delay_saved_sec=80.0,
                    ),
                    TrafficMetric(
                        policy_mode="rl_corridor",
                        avg_density=0.56,
                        avg_wait_time_sec=46.1,
                        queue_length=14,
                        throughput_vph=1810.0,
                        ambulance_travel_sec=74.0,
                        delay_saved_sec=168.0,
                    ),
                ]
            )

        db.commit()
    finally:
        if owns_session:
            db.close()
