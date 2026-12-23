"""Green Corridor MQTT Coordinator managing Junction 1 -> 2 -> 3 preempts, heartbeats, LWT & optional Mosquitto."""
import json
import time
from typing import Any, Callable, Dict, List, Optional

from mqtt_network.broker import EmbeddedMQTTBroker, MqttMessage

try:
    import paho.mqtt.client as paho_mqtt  # type: ignore
except ImportError:
    paho_mqtt = None


class CorridorMqttNetwork:
    """
    Coordinates MQTT pub/sub across Silk Board (J1), Agara (J2), and HSR Layout (J3).
    Uses EmbeddedMQTTBroker for deterministic local simulation & fault injection, and
    optionally mirrors messages to an external Eclipse Mosquitto broker via paho-mqtt.
    """

    def __init__(
        self,
        mode: str = "embedded",
        broker_host: str = "localhost",
        broker_port: int = 1883,
        stale_ttl_sec: float = 15.0,
        heartbeat_interval_sec: float = 2.0,
    ) -> None:
        self.mode = mode
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.heartbeat_interval_sec = heartbeat_interval_sec
        self.broker = EmbeddedMQTTBroker(stale_ttl_sec=stale_ttl_sec)

        self.node_alive: Dict[str, bool] = {"J1": True, "J2": True, "J3": True}
        self.last_heartbeat_wall: Dict[str, float] = {"J1": time.time(), "J2": time.time(), "J3": time.time()}
        self._last_hb_emit: float = 0.0
        self._last_hb_sim_time: float = -999.0
        self._paho_client = None
        self._paho_connected = False

        # Register LWT for each junction node
        for code in ("J1", "J2", "J3"):
            self.broker.register_lwt(
                node_id=code,
                topic=f"corridor/junction/{code}/status",
                payload={"junction": code, "status": "OFFLINE_UNEXPECTED", "lwt": True},
                qos=1,
            )
            self.broker.publish(
                topic=f"corridor/junction/{code}/status",
                payload={"junction": code, "status": "ONLINE", "lwt": False},
                qos=1,
                retained=True,
                sender_node=code,
            )

        if mode == "mosquitto" and paho_mqtt is not None:
            self._try_connect_mosquitto()

    def _try_connect_mosquitto(self) -> None:
        try:
            client = paho_mqtt.Client(paho_mqtt.CallbackAPIVersion.VERSION2, client_id="smart-corridor-core")
            client.will_set(
                "corridor/core/status",
                json.dumps({"status": "OFFLINE_UNEXPECTED"}),
                qos=1,
                retain=True,
            )
            client.connect_async(self.broker_host, self.broker_port, keepalive=30)
            client.loop_start()
            self._paho_client = client
            self._paho_connected = True
        except Exception:
            self._paho_connected = False

    def subscribe_junction_preempt(self, junction_code: str, handler: Callable[[MqttMessage], None]) -> None:
        self.broker.subscribe(f"corridor/junction/{junction_code}/preempt", handler)

    def subscribe_emergency_detected(self, handler: Callable[[MqttMessage], None]) -> None:
        self.broker.subscribe("corridor/emergency/detected", handler)

    def publish_emergency_detected(
        self,
        ambulance_id: str,
        origin_junction: str,
        lane: str,
        confidence: float,
        eta_map: Dict[str, float],
        route: List[str],
        source: str = "cv_yolo",
    ) -> MqttMessage:
        payload = {
            "ambulance_id": ambulance_id,
            "origin_junction": origin_junction,
            "lane": lane,
            "confidence": round(confidence, 3),
            "route": route,
            "eta_map": {k: round(v, 2) for k, v in eta_map.items()},
            "source": source,
            "sent_at": time.time(),
            "ttl_sec": self.broker.stale_ttl_sec,
        }
        msg = self.broker.publish(
            topic="corridor/emergency/detected",
            payload=payload,
            qos=1,
            retained=False,
            sender_node=origin_junction,
        )
        self._mirror_to_mosquitto(msg)
        return msg

    def publish_preempt_command(
        self,
        target_junction: str,
        ambulance_id: str,
        approach_direction: str,
        eta_seconds: float,
        severity: int = 1,
        lead_time_sec: float = 18.0,
        sender_node: str = "J1",
    ) -> MqttMessage:
        payload = {
            "target_junction": target_junction,
            "ambulance_id": ambulance_id,
            "approach_direction": approach_direction,
            "eta_seconds": round(eta_seconds, 2),
            "lead_time_sec": round(lead_time_sec, 2),
            "severity": severity,
            "sent_at": time.time(),
            "ttl_sec": self.broker.stale_ttl_sec,
        }
        msg = self.broker.publish(
            topic=f"corridor/junction/{target_junction}/preempt",
            payload=payload,
            qos=1,
            retained=False,
            sender_node=sender_node,
        )
        self._mirror_to_mosquitto(msg)
        return msg

    def publish_junction_ack(self, junction_code: str, ambulance_id: str, phase: str) -> MqttMessage:
        payload = {
            "junction": junction_code,
            "ambulance_id": ambulance_id,
            "ack_phase": phase,
            "sent_at": time.time(),
        }
        msg = self.broker.publish(
            topic=f"corridor/junction/{junction_code}/ack",
            payload=payload,
            qos=1,
            retained=False,
            sender_node=junction_code,
        )
        self._mirror_to_mosquitto(msg)
        return msg

    def emit_heartbeats_if_due(self, sim_time: float, controllers: Dict[str, Any]) -> None:
        now = time.time()
        sim_due = (sim_time - self._last_hb_sim_time) >= self.heartbeat_interval_sec
        wall_due = (now - self._last_hb_emit) >= self.heartbeat_interval_sec
        if not sim_due and not wall_due:
            return
        self._last_hb_emit = now
        self._last_hb_sim_time = sim_time
        if not self.broker.online:
            return

        for code, alive in self.node_alive.items():
            if not alive:
                continue
            ctrl = controllers.get(code)
            msg = self.broker.publish(
                topic=f"corridor/junction/{code}/heartbeat",
                payload={
                    "junction": code,
                    "phase": ctrl.current_phase.value if ctrl else "UNKNOWN",
                    "sim_time": round(sim_time, 2),
                    "sent_at": now,
                },
                qos=0,
                retained=False,
                sender_node=code,
            )
            if msg.status == "DELIVERED" or msg.status == "NO_SUBSCRIBERS":
                self.last_heartbeat_wall[code] = now
                if ctrl is not None:
                    ctrl.receive_heartbeat(sim_time)

    def kill_broker(self, controllers: Dict[str, Any]) -> None:
        self.broker.kill_broker()
        for ctrl in controllers.values():
            ctrl.mark_network_down()

    def restore_broker(self, sim_time: float, controllers: Dict[str, Any]) -> None:
        self.broker.restore_broker()
        for code, ctrl in controllers.items():
            if self.node_alive.get(code, True):
                ctrl.receive_heartbeat(sim_time)

    def kill_node(self, junction_code: str, controllers: Dict[str, Any]) -> Optional[MqttMessage]:
        self.node_alive[junction_code] = False
        ctrl = controllers.get(junction_code)
        if ctrl is not None:
            ctrl.mark_network_down()
        return self.broker.trigger_lwt(junction_code)

    def restore_node(self, junction_code: str, sim_time: float, controllers: Dict[str, Any]) -> None:
        self.node_alive[junction_code] = True
        self.broker.publish(
            topic=f"corridor/junction/{junction_code}/status",
            payload={"junction": junction_code, "status": "ONLINE", "lwt": False},
            qos=1,
            retained=True,
            sender_node=junction_code,
        )
        ctrl = controllers.get(junction_code)
        if ctrl is not None and self.broker.online:
            ctrl.receive_heartbeat(sim_time)

    def status_snapshot(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "mosquitto_connected": self._paho_connected,
            "broker": self.broker.stats(),
            "nodes": {
                code: {
                    "alive": self.node_alive[code],
                    "last_heartbeat_age_sec": round(max(0.0, time.time() - self.last_heartbeat_wall[code]), 2),
                }
                for code in ("J1", "J2", "J3")
            },
            "recent_logs": self.broker.get_recent_logs(40),
        }

    def _mirror_to_mosquitto(self, msg: MqttMessage) -> None:
        if self._paho_client is not None and self._paho_connected and self.broker.online:
            try:
                self._paho_client.publish(
                    msg.topic,
                    json.dumps(msg.payload),
                    qos=msg.qos,
                    retain=msg.retained,
                )
            except Exception:
                pass
