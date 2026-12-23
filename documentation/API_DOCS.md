# API & WebSocket Documentation

Base URL: `http://127.0.0.1:8000` (Interactive OpenAPI docs at `/docs`)

## Authentication
- `POST /api/auth/login` — Body: `{ "username": "admin", "password": "admin123" }` → Returns HMAC-SHA256 Bearer JWT.
- `GET /api/auth/me` — Requires `Authorization: Bearer <token>`.

## Simulation & Replay
- `GET /api/simulation/state` — Full live snapshot (KPIs, junctions, vehicles, corridors, MQTT, CV status).
- `POST /api/simulation/start` | `/pause` | `/stop` | `/reset`
- `POST /api/simulation/config` — `{ "speed_multiplier": 1.5, "traffic_density_level": 0.7, "control_policy": "rl_corridor" }`
- `POST /api/simulation/dispatch-ambulance` — `{ "axis": "NS" | "EW", "junction_code": "J1"|"J2"|"J3", "priority_level": 1..3 }`
- `POST /api/simulation/dispatch-conflict` — Injects two simultaneous ambulances on conflicting axes (`NS` vs `EW`).
- `GET /api/simulation/replay?limit=120` — Returns recorded historical simulation frames.

## AI Ambulance Detection
- `POST /api/detection/run-demo?mode=ambulance_video|ambulance_image|truck_false_positive_test`
- `POST /api/detection/analyze-image` — Multipart form (`file`, `junction_code`, `trigger_corridor`, `simulate_siren`).
- `POST /api/detection/analyze-video` — Multipart form (`file`, `junction_code`, `trigger_corridor`, `max_frames`).
- `GET / POST /api/detection/config` — Read/update confidence threshold, `confirm_n`, `confirm_m`, `enable_siren_fusion`.

## Junction Control, Network Fault Injection & Reports
- `GET /api/junctions`
- `POST /api/junctions/{code}/override` — `{ "phase": "PHASE_A" | "PHASE_B" }`
- `POST /api/junctions/{code}/preempt` — Trigger emergency preemption at junction.
- `GET /api/network/status` — Broker & junction heartbeat stats + recent MQTT logs.
- `POST /api/network/fault/kill-broker` / `restore-broker`
- `POST /api/network/fault/kill-node` / `restore-node` — `{ "junction_code": "J3" }`
- `GET /api/analytics/summary` — Live KPIs + benchmark comparison.
- `GET /api/analytics/export?format=csv|json` — Downloadable report.
- `GET /api/history/events` — Persistent emergency events, corridors, and alerts.
- `GET /api/health` — System diagnostics.

## Real-Time WebSocket
- `WS /ws/live` — Broadcasts full JSON telemetry snapshot every simulation tick (~5 Hz).
