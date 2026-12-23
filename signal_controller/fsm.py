"""OS-Inspired Finite State Machine Signal Controller with Preemptive Interrupts & Safe Fallback."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from signal_controller.priority_queue import EmergencyPriorityQueue, EmergencyRequest


class SignalPhase(str, Enum):
    PHASE_A = "PHASE_A"  # North-South (Main Bengaluru Silk Board - HSR Corridor) GREEN
    PHASE_B = "PHASE_B"  # East-West (Cross Traffic) GREEN
    YELLOW = "YELLOW"
    ALL_RED = "ALL_RED"
    EMERGENCY_GREEN = "EMERGENCY_GREEN"
    SAFE_FIXED = "SAFE_FIXED"


class LightColor(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


class OSProcessState(str, Enum):
    NORMAL_RL = "NORMAL_RL"
    NORMAL_FIXED = "NORMAL_FIXED"
    INTERRUPT_PENDING = "INTERRUPT_PENDING"
    CONTEXT_SAVED_PREEMPT = "EMERGENCY_GREEN"
    RESTORING_CONTEXT = "RESTORE"
    SAFE_TIMER_FALLBACK = "SAFE_TIMER_FALLBACK"


@dataclass
class SavedOSContext:
    """PCB-style saved execution context when an ambulance interrupt preempts normal control."""

    interrupted_phase: str  # "PHASE_A" or "PHASE_B"
    elapsed_in_phase_sec: float
    normal_mode: str  # "rl" or "fixed"
    rl_action_hint: Optional[int]
    saved_at_sim_time: float
    interrupt_reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "interrupted_phase": self.interrupted_phase,
            "elapsed_in_phase_sec": round(self.elapsed_in_phase_sec, 2),
            "normal_mode": self.normal_mode,
            "rl_action_hint": self.rl_action_hint,
            "saved_at_sim_time": round(self.saved_at_sim_time, 2),
            "interrupt_reason": self.interrupt_reason,
        }


@dataclass
class TransitionAuditEntry:
    sim_time: float
    from_phase: str
    to_phase: str
    os_state: str
    ns_light: str
    ew_light: str
    reason: str


class SignalControllerFSM:
    """
    Safety-critical signal controller modeling an OS interrupt lifecycle:
    PHASE A -> INTERRUPT -> (YELLOW -> ALL_RED) -> EMERGENCY GREEN -> RESTORE -> PHASE B
    """

    def __init__(
        self,
        junction_code: str,
        junction_name: str,
        initial_phase: SignalPhase = SignalPhase.PHASE_A,
        min_green_sec: float = 6.0,
        yellow_sec: float = 2.5,
        all_red_sec: float = 1.5,
        max_preempt_sec: float = 25.0,
        preempt_cooldown_sec: float = 4.0,
        fixed_green_sec: float = 12.0,
        watchdog_timeout_sec: float = 6.0,
    ) -> None:
        self.junction_code = junction_code
        self.junction_name = junction_name

        self.min_green_sec = min_green_sec
        self.yellow_sec = yellow_sec
        self.all_red_sec = all_red_sec
        self.max_preempt_sec = max_preempt_sec
        self.preempt_cooldown_sec = preempt_cooldown_sec
        self.fixed_green_sec = fixed_green_sec
        self.watchdog_timeout_sec = watchdog_timeout_sec

        self.normal_mode: str = "rl"  # "rl" | "fixed"
        self.current_phase: SignalPhase = initial_phase
        self.active_green_direction: str = "NS" if initial_phase == SignalPhase.PHASE_A else "EW"
        self.ns_light: LightColor = LightColor.GREEN if initial_phase == SignalPhase.PHASE_A else LightColor.RED
        self.ew_light: LightColor = LightColor.RED if initial_phase == SignalPhase.PHASE_A else LightColor.GREEN

        self.os_state: OSProcessState = OSProcessState.NORMAL_RL
        self.os_pipeline_trail: List[str] = [initial_phase.value]

        self.sim_time: float = 0.0
        self.phase_elapsed_sec: float = 0.0
        self.last_preempt_ended_at: float = -999.0

        # Clearance transition target
        self._clearance_from_dir: Optional[str] = None
        self._clearance_target_dir: Optional[str] = None
        self._clearance_target_phase: Optional[SignalPhase] = None
        self._clearance_target_reason: str = ""

        # OS context save / restore
        self.saved_context: Optional[SavedOSContext] = None
        self.priority_queue = EmergencyPriorityQueue()
        self.active_ambulance_id: Optional[str] = None
        self.preempt_elapsed_sec: float = 0.0

        # Network watchdog
        self.network_online: bool = True
        self.last_heartbeat_sim_time: float = 0.0
        self.in_safe_fallback: bool = False

        self.audit_log: List[TransitionAuditEntry] = []

    def assert_safety_invariant(self) -> None:
        """Hard safety invariant: conflicting directions may NEVER be green simultaneously."""
        if self.ns_light == LightColor.GREEN and self.ew_light == LightColor.GREEN:
            raise RuntimeError(
                f"SAFETY VIOLATION at {self.junction_code}: Conflicting NS and EW lights both GREEN!"
            )

    def receive_heartbeat(self, sim_time: float) -> None:
        """Reset watchdog timer on valid MQTT heartbeat or broker health confirmation."""
        self.last_heartbeat_sim_time = sim_time
        if not self.network_online or self.in_safe_fallback:
            self.network_online = True
            self.in_safe_fallback = False
            if self.os_state == OSProcessState.SAFE_TIMER_FALLBACK:
                self.os_state = OSProcessState.NORMAL_RL if self.normal_mode == "rl" else OSProcessState.NORMAL_FIXED
                self._record_audit("NETWORK_RESTORED", "MQTT heartbeat restored; exiting SAFE_FIXED fallback")

    def mark_network_down(self) -> None:
        """Explicit fault injection or broker-loss callback."""
        self.network_online = False
        self._enter_safe_fallback("MQTT broker/link lost; engaging local safe fixed-time fallback")

    def set_normal_mode(self, mode: str) -> None:
        if mode in ("rl", "fixed"):
            self.normal_mode = mode
            if self.os_state in (OSProcessState.NORMAL_RL, OSProcessState.NORMAL_FIXED):
                self.os_state = OSProcessState.NORMAL_RL if mode == "rl" else OSProcessState.NORMAL_FIXED

    def raise_emergency_interrupt(self, req: EmergencyRequest) -> bool:
        """Enqueue an ambulance emergency interrupt request."""
        if req.ambulance_id != self.active_ambulance_id:
            if (self.sim_time - self.last_preempt_ended_at) < self.preempt_cooldown_sec and self.active_ambulance_id is None:
                # Rate-limit back-to-back spurious triggers only when queue was idle
                pass
        self.priority_queue.push_or_update(req)
        return True

    def clear_ambulance(self, ambulance_id: str) -> None:
        """Mark an ambulance as having cleared this junction."""
        self.priority_queue.remove(ambulance_id)
        if self.active_ambulance_id == ambulance_id:
            self.active_ambulance_id = None
            self.preempt_elapsed_sec = 0.0
            # Check if another ambulance is queued; otherwise restore saved OS context
            next_req = self.priority_queue.peek()
            if next_req is not None:
                self._engage_emergency_for_request(next_req)
            else:
                self._restore_saved_context("Ambulance passed junction; restoring saved OS context")

    def request_normal_phase_switch(self, target_phase: SignalPhase, reason: str = "RL policy action") -> bool:
        """Request a phase change during normal (non-emergency, non-clearance) operation."""
        if self.active_ambulance_id is not None or self.priority_queue.peek() is not None:
            return False
        if self.current_phase in (SignalPhase.YELLOW, SignalPhase.ALL_RED):
            return False
        target_dir = "NS" if target_phase == SignalPhase.PHASE_A else "EW"
        if target_dir == self.active_green_direction:
            return False
        if self.phase_elapsed_sec < self.min_green_sec:
            return False

        self._begin_clearance(
            target_dir=target_dir,
            target_phase=SignalPhase.SAFE_FIXED if self.in_safe_fallback else target_phase,
            reason=reason,
        )
        return True

    def step(self, dt: float, desired_rl_phase: Optional[SignalPhase] = None) -> None:
        """Advance signal state machine by `dt` seconds."""
        self.sim_time += dt
        self.phase_elapsed_sec += dt

        # 1. Watchdog check for MQTT network availability
        if self.network_online and (self.sim_time - self.last_heartbeat_sim_time) > self.watchdog_timeout_sec:
            self.network_online = False
            self._enter_safe_fallback("Watchdog timeout: no MQTT heartbeat received")

        # 2. If currently executing YELLOW -> ALL_RED safety clearance
        if self.current_phase == SignalPhase.YELLOW:
            if self.phase_elapsed_sec >= self.yellow_sec:
                self._enter_all_red()
            self.assert_safety_invariant()
            return

        if self.current_phase == SignalPhase.ALL_RED:
            if self.phase_elapsed_sec >= self.all_red_sec:
                self._complete_clearance_to_target()
            self.assert_safety_invariant()
            return

        # 3. Active Emergency Preemption Monitoring
        if self.active_ambulance_id is not None:
            self.preempt_elapsed_sec += dt
            if self.preempt_elapsed_sec >= self.max_preempt_sec:
                # Safety cap prevents indefinite starvation of cross streets on false-positive lock
                expired_id = self.active_ambulance_id
                self.priority_queue.remove(expired_id)
                self.active_ambulance_id = None
                self.preempt_elapsed_sec = 0.0
                self.last_preempt_ended_at = self.sim_time
                self._restore_saved_context(
                    f"Max preempt cap ({self.max_preempt_sec}s) reached for {expired_id}; restoring normal cycle"
                )
            self.assert_safety_invariant()
            return

        # 4. Pending Emergency Interrupt Check (respecting cooldown unless network active)
        pending = self.priority_queue.peek()
        if pending is not None and not self.in_safe_fallback:
            self._engage_emergency_for_request(pending)
            self.assert_safety_invariant()
            return

        # 5. Safe Fixed-Time Fallback Cycle (independent of network/RL)
        if self.in_safe_fallback:
            if self.phase_elapsed_sec >= self.fixed_green_sec:
                next_dir = "EW" if self.active_green_direction == "NS" else "NS"
                self._begin_clearance(
                    target_dir=next_dir,
                    target_phase=SignalPhase.SAFE_FIXED,
                    reason="Local safe fixed-time timer cycle",
                )
            self.assert_safety_invariant()
            return

        # 6. Normal Operation (RL or Fixed-Time)
        if self.normal_mode == "fixed":
            if self.phase_elapsed_sec >= self.fixed_green_sec:
                next_phase = SignalPhase.PHASE_B if self.active_green_direction == "NS" else SignalPhase.PHASE_A
                self.request_normal_phase_switch(next_phase, reason="Fixed-time cycle")
        else:
            if desired_rl_phase is not None and desired_rl_phase in (SignalPhase.PHASE_A, SignalPhase.PHASE_B):
                self.request_normal_phase_switch(desired_rl_phase, reason="RL agent phase optimization")

        self.assert_safety_invariant()

    def _enter_safe_fallback(self, reason: str) -> None:
        self.in_safe_fallback = True
        self.os_state = OSProcessState.SAFE_TIMER_FALLBACK
        if self.current_phase not in (SignalPhase.YELLOW, SignalPhase.ALL_RED):
            self.current_phase = SignalPhase.SAFE_FIXED
        self._append_trail("SAFE_FIXED")
        self._record_audit(self.current_phase.value, reason)

    def _engage_emergency_for_request(self, req: EmergencyRequest) -> None:
        """Save OS context if not already saved and safely transition to EMERGENCY_GREEN."""
        if self.saved_context is None:
            interrupted_phase = "PHASE_A" if self.active_green_direction == "NS" else "PHASE_B"
            self.saved_context = SavedOSContext(
                interrupted_phase=interrupted_phase,
                elapsed_in_phase_sec=self.phase_elapsed_sec,
                normal_mode=self.normal_mode,
                rl_action_hint=0 if interrupted_phase == "PHASE_A" else 1,
                saved_at_sim_time=self.sim_time,
                interrupt_reason=f"Emergency {req.ambulance_id} ({req.source}, conf={req.confidence:.2f})",
            )
            self._append_trail("INTERRUPT")

        self.active_ambulance_id = req.ambulance_id
        self.preempt_elapsed_sec = 0.0
        target_dir = req.approach_direction if req.approach_direction in ("NS", "EW") else "NS"

        if self.active_green_direction == target_dir and self.current_phase in (
            SignalPhase.PHASE_A,
            SignalPhase.PHASE_B,
            SignalPhase.EMERGENCY_GREEN,
        ):
            # Same direction already green: hold green safely without flashing yellow
            self.current_phase = SignalPhase.EMERGENCY_GREEN
            self.os_state = OSProcessState.CONTEXT_SAVED_PREEMPT
            self._set_lights_for_green(target_dir)
            self._append_trail("EMERGENCY_GREEN")
            self._record_audit("EMERGENCY_GREEN", f"Preempted (same-direction hold) for {req.ambulance_id}")
        else:
            # Conflicting direction is green: MUST complete Yellow + All-Red clearance first!
            self.os_state = OSProcessState.INTERRUPT_PENDING
            self._begin_clearance(
                target_dir=target_dir,
                target_phase=SignalPhase.EMERGENCY_GREEN,
                reason=f"Safety clearance before EMERGENCY_GREEN for {req.ambulance_id}",
            )

    def _restore_saved_context(self, reason: str) -> None:
        self.last_preempt_ended_at = self.sim_time
        ctx = self.saved_context
        self.saved_context = None

        # Restore into the opposite/next normal phase so cross-street queue gets served cleanly,
        # matching PHASE A -> INTERRUPT -> EMERGENCY GREEN -> RESTORE -> PHASE B
        if ctx is not None:
            restore_phase = (
                SignalPhase.PHASE_B if ctx.interrupted_phase == "PHASE_A" else SignalPhase.PHASE_A
            )
        else:
            restore_phase = SignalPhase.PHASE_B if self.active_green_direction == "NS" else SignalPhase.PHASE_A

        target_dir = "NS" if restore_phase == SignalPhase.PHASE_A else "EW"
        self.os_state = OSProcessState.RESTORING_CONTEXT
        self._append_trail("RESTORE")

        if target_dir == self.active_green_direction:
            self.current_phase = restore_phase
            self.phase_elapsed_sec = 0.0
            self.os_state = OSProcessState.NORMAL_RL if self.normal_mode == "rl" else OSProcessState.NORMAL_FIXED
            self._set_lights_for_green(target_dir)
            self._append_trail(restore_phase.value)
            self._record_audit(restore_phase.value, reason)
        else:
            self._begin_clearance(
                target_dir=target_dir,
                target_phase=restore_phase,
                reason=reason,
            )

    def _begin_clearance(self, target_dir: str, target_phase: SignalPhase, reason: str) -> None:
        prev_phase = self.current_phase.value
        self._clearance_from_dir = self.active_green_direction
        self._clearance_target_dir = target_dir
        self._clearance_target_phase = target_phase
        self._clearance_target_reason = reason

        self.current_phase = SignalPhase.YELLOW
        self.phase_elapsed_sec = 0.0
        if self.active_green_direction == "NS":
            self.ns_light = LightColor.YELLOW
            self.ew_light = LightColor.RED
        else:
            self.ns_light = LightColor.RED
            self.ew_light = LightColor.YELLOW
        self.assert_safety_invariant()
        self._record_audit(prev_phase, f"YELLOW clearance initiated: {reason}")

    def _enter_all_red(self) -> None:
        self.current_phase = SignalPhase.ALL_RED
        self.phase_elapsed_sec = 0.0
        self.ns_light = LightColor.RED
        self.ew_light = LightColor.RED
        self.assert_safety_invariant()
        self._record_audit("YELLOW", "ALL_RED safety clearance buffer")

    def _complete_clearance_to_target(self) -> None:
        target_dir = self._clearance_target_dir or "NS"
        target_phase = self._clearance_target_phase or SignalPhase.PHASE_A
        reason = self._clearance_target_reason

        self.active_green_direction = target_dir
        self.current_phase = target_phase
        self.phase_elapsed_sec = 0.0
        self._set_lights_for_green(target_dir)

        if target_phase == SignalPhase.EMERGENCY_GREEN:
            self.os_state = OSProcessState.CONTEXT_SAVED_PREEMPT
            self._append_trail("EMERGENCY_GREEN")
        elif target_phase == SignalPhase.SAFE_FIXED or self.in_safe_fallback:
            self.os_state = OSProcessState.SAFE_TIMER_FALLBACK
            self._append_trail("SAFE_FIXED")
        else:
            self.os_state = OSProcessState.NORMAL_RL if self.normal_mode == "rl" else OSProcessState.NORMAL_FIXED
            self._append_trail(target_phase.value)

        self._clearance_from_dir = None
        self._clearance_target_dir = None
        self._clearance_target_phase = None
        self._clearance_target_reason = ""
        self.assert_safety_invariant()
        self._record_audit("ALL_RED", reason or f"Switched to {target_phase.value}")

    def _set_lights_for_green(self, direction: str) -> None:
        if direction == "NS":
            self.ns_light = LightColor.GREEN
            self.ew_light = LightColor.RED
        else:
            self.ns_light = LightColor.RED
            self.ew_light = LightColor.GREEN

    def _append_trail(self, step_name: str) -> None:
        if not self.os_pipeline_trail or self.os_pipeline_trail[-1] != step_name:
            self.os_pipeline_trail.append(step_name)
            if len(self.os_pipeline_trail) > 8:
                self.os_pipeline_trail = self.os_pipeline_trail[-8:]

    def _record_audit(self, from_phase: str, reason: str) -> None:
        self.audit_log.append(
            TransitionAuditEntry(
                sim_time=round(self.sim_time, 2),
                from_phase=from_phase,
                to_phase=self.current_phase.value,
                os_state=self.os_state.value,
                ns_light=self.ns_light.value,
                ew_light=self.ew_light.value,
                reason=reason,
            )
        )
        if len(self.audit_log) > 100:
            self.audit_log = self.audit_log[-100:]

    def snapshot(self) -> Dict[str, Any]:
        return {
            "junction_code": self.junction_code,
            "junction_name": self.junction_name,
            "current_phase": self.current_phase.value,
            "active_green_direction": self.active_green_direction,
            "ns_light": self.ns_light.value,
            "ew_light": self.ew_light.value,
            "os_state": self.os_state.value,
            "os_pipeline_trail": list(self.os_pipeline_trail),
            "normal_mode": self.normal_mode,
            "phase_elapsed_sec": round(self.phase_elapsed_sec, 1),
            "emergency_priority": self.active_ambulance_id is not None,
            "active_ambulance_id": self.active_ambulance_id,
            "preempt_elapsed_sec": round(self.preempt_elapsed_sec, 1),
            "queue_size": len(self.priority_queue),
            "priority_queue": [r.to_dict() for r in self.priority_queue.list_ordered()],
            "saved_context": self.saved_context.to_dict() if self.saved_context else None,
            "network_online": self.network_online,
            "in_safe_fallback": self.in_safe_fallback,
        }
