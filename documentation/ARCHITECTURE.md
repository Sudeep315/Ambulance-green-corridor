# System Architecture — SMART CORRIDOR AI

## End-to-End 5-Layer Data & Control Flow

```mermaid
flowchart TD
    SIM["1. Traffic Simulator & RL Layer\nBengaluru Corridor (Silk Board -> Agara -> HSR)\nNumPy Q-Learning / Optional SUMO + SUMO-RL"] --> CV
    CV["2. Computer Vision & Acoustic Layer\nYOLOv8 (optional) / OpenCV Emergency CV\nN-of-M Temporal Smoothing + FFT Siren Fusion"] --> OS
    OS["3. OS Priority Interrupt Controller\nFinite State Machine + Min-Heap Priority Queue\nContext Save/Restore + Safe Yellow/All-Red Clearance"] --> MQTT
    MQTT["4. Real-Time MQTT Green Corridor Network\nEmbedded Broker + Optional Eclipse Mosquitto\nQoS 1 Preempts, Heartbeats, LWT, Stale Rejection, Safe Fallback"] --> API
    API["5. FastAPI Backend + WebSockets + React Dashboard\nLive Map, Signal Monitor, Fault Injection, Replay & Reports"]
```

## OS-Inspired Interrupt Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PHASE_A
    PHASE_A --> YELLOW: RL Switch or Emergency Interrupt (EW)
    PHASE_A --> EMERGENCY_GREEN: Emergency Interrupt (NS Hold) + Context Save
    YELLOW --> ALL_RED: 2.5s Clearance
    ALL_RED --> EMERGENCY_GREEN: Preempt Target Direction
    ALL_RED --> PHASE_B: Normal / Context Restore
    EMERGENCY_GREEN --> YELLOW: Ambulance Cleared -> Restore Context
    PHASE_A --> SAFE_FIXED: MQTT Watchdog Timeout / Broker Kill
    PHASE_B --> SAFE_FIXED: MQTT Watchdog Timeout / Broker Kill
    SAFE_FIXED --> PHASE_A: Broker / Heartbeat Restored
```

## Honest Separation of AI, Simulation, and Deterministic Logic

1. **Implemented AI / ML**:
   - **Reinforcement Learning (`reinforcement_learning/rl_agent.py`)**: Tabular Q-Learning agent optimizing normal-traffic phase switches from `(phase, elapsed, ns_queue, ew_queue)` with reward based on waiting-time reduction (`benchmark.py` trains and persists `q_table.npy`).
   - **Computer Vision (`ai_detection/detector.py`)**: Uses Ultralytics YOLOv8 when weights exist (`datasets/models/ambulance_yolov8n.pt`); otherwise runs a transparent OpenCV multi-cue emergency detector (`opencv_emergency_cv`) with `N-of-M` frame confirmation (`3/5` frames) and NumPy FFT acoustic siren fusion (`ai_detection/siren_detector.py`).
2. **Deterministic Simulation & Safety**:
   - **Signal FSM (`signal_controller/fsm.py`)**: Strictly deterministic safety rules (never conflicting greens, mandatory yellow + all-red clearance, min-green, max-preempt cap, watchdog fixed-time fallback).
   - **Physics Simulator (`traffic_simulation/corridor_sim.py`)**: Built-in multi-junction car-following + blue-light yielding simulator, with optional Eclipse SUMO + TraCI (`traffic_simulation/sumo_corridor/`) when SUMO is installed.
