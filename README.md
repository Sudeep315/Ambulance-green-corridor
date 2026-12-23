# SMART CORRIDOR AI
### Intelligent Ambulance Green Corridor & Emergency Traffic Management System

A full-stack smart-city emergency traffic platform modeled on Bengaluru's **Silk Board → Agara → HSR Layout** corridor. Built with **FastAPI, WebSockets, SQLAlchemy, OpenCV/YOLOv8, NumPy RL + SUMO-RL, OS-Style Preemptive FSM, MQTT (Embedded + Eclipse Mosquitto), and React + Tailwind + Leaflet + Recharts**.

---

## Core Architecture

1. **Traffic Simulator & RL (`traffic_simulation/`, `reinforcement_learning/`)**
   - Real-time multi-junction Bengaluru corridor simulator with cars, buses, trucks, motorcycles, and blue-light yielding ambulances.
   - NumPy Tabular Q-Learning agent (`RLSignalAgent`) + benchmark suite (`benchmark.py`), plus ready-to-run Eclipse SUMO + TraCI + SUMO-RL (`sumo_corridor/`, `train_sb3.py`).
2. **AI Ambulance Detection (`ai_detection/`)**
   - Automatically loads Ultralytics YOLOv8 when weights exist (`datasets/models/ambulance_yolov8n.pt`) and transparently falls back to a calibrated OpenCV emergency vehicle detector (`opencv_emergency_cv`) when weights aren't provided.
   - `3-of-5` multi-frame temporal smoothing gate prevents white-truck false positives.
   - Optional NumPy FFT **Siren Audio Fusion** (`620–1600 Hz` sweep detection).
3. **OS-Style Priority Interrupt Controller (`signal_controller/`)**
   - Models `PHASE_A → INTERRUPT → (YELLOW → ALL_RED) → EMERGENCY_GREEN → RESTORE → PHASE_B`.
   - Deterministic min-heap priority queue handles multiple conflicting ambulances without flapping.
   - Enforces hard safety invariants (conflicting directions never green simultaneously).
4. **MQTT Green Corridor Network (`mqtt_network/`)**
   - Pub/sub coordination (`corridor/emergency/detected`, `corridor/junction/{id}/preempt`, `ack`, `heartbeat`, `status` LWT).
   - Supports both embedded local broker (with live fault injection) and external Eclipse Mosquitto via `paho-mqtt`.
   - Automatic per-junction watchdog **Safe Fixed-Time Fallback** if the broker or network goes down.
5. **Command Centre Dashboard (`frontend/`) & Backend (`backend/`)**
   - 10-view React + Vite + Tailwind + Framer Motion + Leaflet + Recharts UI streamed live over WebSockets (`/ws/live`).
   - 10-table SQLAlchemy database (`database/models.py`) supporting SQLite (zero-config local) and PostgreSQL (Docker).

---

## Quick Start (Local)

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Generate sample camera media & run RL benchmark
python -m datasets.generate_demo_media
python -m reinforcement_learning.benchmark

# 3. Start FastAPI backend + WebSockets (port 8000)
uvicorn backend.main:app --host 0.0.0.0 --port 8000

# 4. In a second terminal, start React dashboard (port 5173)
cd frontend
npm install
npm run dev
```

Login with **`admin` / `admin123`** or **`operator` / `operator123`**.

---

## Running Tests

```bash
pytest
```

Covers OS FSM safety invariants, context save/restore, priority queue conflict resolution, MQTT QoS 1 & stale-message rejection, broker-kill fallback, AI detection false-positive rejection, siren fusion, FastAPI REST endpoints, and WebSockets.

---

## Documentation
- [System Architecture](documentation/ARCHITECTURE.md)
- [Database ER Diagram](documentation/DATABASE_ER.md)
- [API & WebSocket Reference](documentation/API_DOCS.md)
- [Project Report, Execution & Interview Guide](documentation/PROJECT_REPORT_AND_GUIDE.md)
