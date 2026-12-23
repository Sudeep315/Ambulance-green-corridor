"""End-to-end Simulator, API, WebSocket, and Fault-Injection Integration Tests."""
from fastapi.testclient import TestClient
from backend.main import app
from traffic_simulation.corridor_sim import BengaluruCorridorSimulator


def test_simulator_corridor_and_conflict_safety():
    sim = BengaluruCorridorSimulator(seed=7)
    sim.set_policy("rl_corridor")
    sim.dispatch_conflicting_scenario()

    for _ in range(180):
        sim.step(0.2)
        for ctrl in sim.controllers.values():
            ctrl.assert_safety_invariant()

    snap = sim.snapshot()
    assert snap["kpis"]["total_junctions"] == 3
    assert snap["sim_time"] > 30.0


def test_fastapi_endpoints_and_websocket():
    with TestClient(app) as client:
        # 1. Health check
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "HEALTHY"

        # 2. Login
        r_login = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
        assert r_login.status_code == 200
        token = r_login.json()["access_token"]

        r_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r_me.status_code == 200
        assert r_me.json()["username"] == "admin"

        # 3. Demo CV detection (truck false positive vs video ambulance)
        r_truck = client.post("/api/detection/run-demo?mode=truck_false_positive_test&trigger_corridor=false")
        assert r_truck.status_code == 200
        assert r_truck.json()["emergency_confirmed"] is False

        r_vid = client.post("/api/detection/run-demo?mode=ambulance_video&trigger_corridor=true")
        assert r_vid.status_code == 200
        assert r_vid.json()["emergency_confirmed"] is True
        assert r_vid.json()["corridor_action"]["corridor_activated"] is True

        # 4. Network fault injection & restore
        r_kill = client.post("/api/network/fault/kill-broker")
        assert r_kill.status_code == 200
        assert r_kill.json()["broker"]["online"] is False

        r_restore = client.post("/api/network/fault/restore-broker")
        assert r_restore.status_code == 200
        assert r_restore.json()["broker"]["online"] is True

        # 5. CSV report export
        r_csv = client.get("/api/analytics/export?format=csv")
        assert r_csv.status_code == 200
        assert "Event Code" in r_csv.text

        # 6. WebSocket live stream
        with client.websocket_connect("/ws/live") as ws:
            payload = ws.receive_json()
            assert "kpis" in payload
            assert len(payload["junctions"]) == 3
