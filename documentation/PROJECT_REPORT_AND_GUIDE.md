# Final Project Report, Execution Guide & Interview Prep

## 1. Executive Summary
**SMART CORRIDOR AI** solves the "stuck ambulance at smart traffic lights" problem modeled on Bengaluru's Silk Board → Agara → HSR Layout corridor. While adaptive RL signals minimize average vehicle waiting time, they do not detect approaching ambulances or coordinate neighboring junctions. Our platform combines:
- **RL Normal Control** (NumPy Q-Learning + optional SUMO-RL/SB3)
- **Computer Vision + Siren Fusion** (YOLOv8 / OpenCV Emergency CV + `3-of-5` temporal gate + FFT acoustic siren fusion)
- **OS-Style Preemptive Interrupt Controller** (FSM with mandatory yellow/all-red clearance, PCB context save/restore, and deterministic min-heap priority queue)
- **MQTT Green Corridor Network** (QoS 1 preempt commands, heartbeats, LWT, stale-message rejection, and automatic watchdog safe fixed-time fallback)
- **Smart-City Command Centre UI** (React + Leaflet + Recharts + WebSockets + Replay + Fault Injection)

## 2. Measured Benchmark Results (`reinforcement_learning/benchmark.py`, seeds `[11, 22, 33]`)
| Control Policy | Mean Ambulance Travel (s) | Mean Vehicle Wait (s) | Throughput (veh/hr) |
|---|---:|---:|---:|
| Fixed-Time Baseline | 126.53 | 6.67 | 2029.1 |
| RL Only | 104.40 | 5.60 | 2056.4 |
| **RL + Green Corridor** | **91.73** | 14.60 | 1903.6 |

- **Measured Ambulance Delay Saved**: **34.80 seconds** (**27.5% faster** corridor transit across 1.8 km) compared to Fixed-Time baseline.
- **Honest Trade-off**: Cross-street wait rises from 5.60s to 14.60s during active emergency preemption windows, proving why max-preempt caps (`25–28s`) and safe context restoration are critical.

## 3. Local Installation & Execution Guide (Windows / Linux / macOS)

### Backend
```bash
cd ambulance-green-corridor
pip install -r requirements.txt
python -m datasets.generate_demo_media
python -m reinforcement_learning.benchmark
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend
```bash
cd ambulance-green-corridor/frontend
npm install
npm run dev
```
Open `http://localhost:5173` and sign in with `admin` / `admin123` (or `operator` / `operator123`).

### Full Docker Stack (PostgreSQL + Eclipse Mosquitto + Backend + Frontend)
```bash
docker compose up --build
```

## 4. Demonstration Scenario Script (60-Second Walkthrough)
1. **Login** as `admin` / `admin123` → land on **Command Dashboard** showing live Silk Board → Agara → HSR map & WebSocket telemetry.
2. Open **Ambulance Detection** → click **White Truck Test** (proves 0 false positives), then click **Run Demo Corridor Video** (confirms ambulance at `3/5` frames with siren fusion and auto-activates Green Corridor).
3. Switch to **Traffic Simulation** & **Junction Control** → watch `J1 -> J2 -> J3` turn green ahead of `AMB-101` while displaying `PHASE A -> INTERRUPT -> EMERGENCY GREEN -> RESTORE -> PHASE B` and saved PCB context.
4. Click **Inject Dual-Ambulance Conflict** → observe deterministic Priority Queue ordering (`P1` served before `P2`, zero conflicting greens).
5. Open **MQTT Network** → click **Fault Inject: Kill MQTT Broker** → observe all junctions immediately drop into local `SAFE_FIXED` timer fallback; click **Restore Broker** to recover.
6. Open **Analytics & Reports** → inspect RL vs Corridor chart and export CSV/JSON report.

## 5. Interview Questions & Strong Answers
- **Q: Why RL for traffic lights instead of fixed timing?**  
  *A:* Traffic density varies asymmetrically across approaches. Our Q-learning agent reduced normal vehicle wait from 6.67s to 5.60s and ambulance travel from 126.53s to 104.40s even before corridor preemption.
- **Q: How do you avoid false ambulance alarms from white vans/trucks?**  
  *A:* Multi-cue detection (emergency livery/beacon + optional FFT siren fusion) combined with a `3-of-5` temporal confirmation gate, a `0.62` confidence threshold, and a `25–28s` max preempt cap.
- **Q: Why is your preemption controller safe?**  
  *A:* It enforces a hard safety invariant (`not (ns == GREEN and ew == GREEN)`), always completes `YELLOW (2.5s) -> ALL_RED (1.5s)` clearance before switching conflicting directions, saves the interrupted phase in a PCB-style context object, and restores normal RL scheduling afterwards.
- **Q: What happens if MQTT or a junction node fails?**  
  *A:* Last Will & Testament (`OFFLINE_UNEXPECTED`) exposes dead nodes immediately, stale messages older than `TTL` are rejected, and each junction's local watchdog switches to a safe fixed-time fallback without needing central commands.
