"""Tests for MQTT Green Corridor pub/sub, QoS 1, LWT, stale rejection & broker fault injection."""
import time
from mqtt_network.corridor_network import CorridorMqttNetwork
from signal_controller.fsm import SignalControllerFSM, SignalPhase


def test_mqtt_qos1_and_stale_message_rejection():
    net = CorridorMqttNetwork(mode="embedded", stale_ttl_sec=5.0)
    received = []
    net.subscribe_junction_preempt("J2", lambda m: received.append(m.payload))

    # Fresh message -> ACKED
    msg_ok = net.publish_preempt_command("J2", "AMB-101", "NS", eta_seconds=12.0)
    assert msg_ok.status == "ACKED"
    assert len(received) == 1

    # Stale message (sent 30 seconds ago) -> REJECTED_STALE
    stale_msg = net.broker.publish(
        topic="corridor/junction/J2/preempt",
        payload={"ambulance_id": "AMB-OLD", "sent_at": time.time() - 30.0, "ttl_sec": 5.0},
        qos=1,
        sender_node="J1",
    )
    assert stale_msg.status == "REJECTED_STALE"
    assert len(received) == 1


def test_broker_kill_forces_safe_fallback_and_restore_recovers():
    net = CorridorMqttNetwork(mode="embedded")
    controllers = {
        "J1": SignalControllerFSM("J1", "Silk Board", SignalPhase.PHASE_A),
        "J2": SignalControllerFSM("J2", "Agara", SignalPhase.PHASE_B),
        "J3": SignalControllerFSM("J3", "HSR", SignalPhase.PHASE_B),
    }

    net.kill_broker(controllers)
    assert net.broker.online is False
    for ctrl in controllers.values():
        assert ctrl.in_safe_fallback is True
        assert ctrl.network_online is False

    # Dropped while offline
    dropped = net.publish_preempt_command("J2", "AMB-99", "NS", eta_seconds=10.0)
    assert dropped.status == "DROPPED_BROKER_OFFLINE"

    # Restore broker
    net.restore_broker(10.0, controllers)
    assert net.broker.online is True
    for ctrl in controllers.values():
        assert ctrl.in_safe_fallback is False
        assert ctrl.network_online is True


def test_node_kill_triggers_last_will_testament():
    net = CorridorMqttNetwork(mode="embedded")
    controllers = {"J3": SignalControllerFSM("J3", "HSR", SignalPhase.PHASE_A)}
    lwt = net.kill_node("J3", controllers)
    assert lwt is not None
    assert lwt.payload["status"] == "OFFLINE_UNEXPECTED"
    assert lwt.payload["lwt"] is True
    assert controllers["J3"].in_safe_fallback is True
