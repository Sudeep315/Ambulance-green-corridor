"""Unit and safety-invariant tests for the OS-Inspired Priority Signal Controller."""
from signal_controller.fsm import LightColor, OSProcessState, SignalControllerFSM, SignalPhase
from signal_controller.priority_queue import EmergencyRequest


def test_never_conflicting_greens_during_emergency_switch():
    fsm = SignalControllerFSM("J1", "Silk Board", initial_phase=SignalPhase.PHASE_A)
    # Ambulance arrives on conflicting EW cross-street while NS is GREEN
    req = EmergencyRequest(
        ambulance_id="AMB-1",
        junction_code="J1",
        approach_direction="EW",
        lane="EW_CROSS",
        eta_seconds=6.0,
        severity=1,
        timestamp=1.0,
    )
    fsm.raise_emergency_interrupt(req)

    seen_phases = []
    for _ in range(40):
        fsm.receive_heartbeat(fsm.sim_time)
        fsm.step(0.5)
        seen_phases.append(fsm.current_phase)
        assert not (fsm.ns_light == LightColor.GREEN and fsm.ew_light == LightColor.GREEN)

    assert SignalPhase.YELLOW in seen_phases
    assert SignalPhase.ALL_RED in seen_phases
    assert SignalPhase.EMERGENCY_GREEN in seen_phases
    assert fsm.ew_light == LightColor.GREEN
    assert fsm.ns_light == LightColor.RED


def test_os_context_save_and_restore_pipeline():
    fsm = SignalControllerFSM("J1", "Silk Board", initial_phase=SignalPhase.PHASE_A)
    for _ in range(6):
        fsm.receive_heartbeat(fsm.sim_time)
        fsm.step(0.5)

    req = EmergencyRequest(
        ambulance_id="AMB-2",
        junction_code="J1",
        approach_direction="NS",
        lane="NS_1",
        eta_seconds=5.0,
        severity=1,
        timestamp=3.0,
    )
    fsm.raise_emergency_interrupt(req)
    fsm.receive_heartbeat(fsm.sim_time)
    fsm.step(0.5)

    assert fsm.current_phase == SignalPhase.EMERGENCY_GREEN
    assert fsm.saved_context is not None
    assert fsm.saved_context.interrupted_phase == "PHASE_A"

    # Ambulance clears -> should restore into PHASE_B after clearance
    fsm.clear_ambulance("AMB-2")
    for _ in range(15):
        fsm.receive_heartbeat(fsm.sim_time)
        fsm.step(0.5)

    assert fsm.saved_context is None
    assert fsm.current_phase == SignalPhase.PHASE_B
    assert fsm.ew_light == LightColor.GREEN


def test_multiple_ambulance_deterministic_priority_queue():
    fsm = SignalControllerFSM("J2", "Agara", initial_phase=SignalPhase.PHASE_A)
    # Lower severity (P2) arrives first, then critical P1 arrives
    r_p2 = EmergencyRequest("AMB-LOW", "J2", "EW", "EW_1", eta_seconds=4.0, severity=2, timestamp=1.0)
    r_p1 = EmergencyRequest("AMB-CRIT", "J2", "NS", "NS_1", eta_seconds=8.0, severity=1, timestamp=1.5)
    fsm.raise_emergency_interrupt(r_p2)
    fsm.raise_emergency_interrupt(r_p1)

    ordered = fsm.priority_queue.list_ordered()
    assert ordered[0].ambulance_id == "AMB-CRIT"
    assert ordered[1].ambulance_id == "AMB-LOW"

    fsm.receive_heartbeat(fsm.sim_time)
    fsm.step(0.5)
    assert fsm.active_ambulance_id == "AMB-CRIT"


def test_watchdog_timeout_triggers_safe_fixed_fallback():
    fsm = SignalControllerFSM("J3", "HSR", initial_phase=SignalPhase.PHASE_A, watchdog_timeout_sec=4.0)
    # Advance without sending heartbeats
    for _ in range(12):
        fsm.step(0.5)

    assert fsm.in_safe_fallback is True
    assert fsm.network_online is False
    assert fsm.os_state == OSProcessState.SAFE_TIMER_FALLBACK
