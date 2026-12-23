"""Embedded MQTT Broker & optional Paho-MQTT Mosquitto bridge with QoS 1, LWT, Retained & Stale Rejection."""
from dataclasses import dataclass, field
import fnmatch
import json
import time
from typing import Any, Callable, Dict, List, Optional


@dataclass
class MqttMessage:
    topic: str
    payload: Dict[str, Any]
    qos: int = 1
    retained: bool = False
    sender_node: str = "system"
    timestamp: float = field(default_factory=time.time)
    status: str = "DELIVERED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "payload": self.payload,
            "qos": self.qos,
            "retained": self.retained,
            "sender_node": self.sender_node,
            "timestamp": round(self.timestamp, 3),
            "status": self.status,
        }


def mqtt_topic_matches(pattern: str, topic: str) -> bool:
    """Match MQTT '+' and '#' wildcards."""
    p_parts = pattern.split("/")
    t_parts = topic.split("/")
    for i, part in enumerate(p_parts):
        if part == "#":
            return True
        if i >= len(t_parts):
            return False
        if part != "+" and part != t_parts[i]:
            return False
    return len(p_parts) == len(t_parts)


class EmbeddedMQTTBroker:
    """
    In-process MQTT-semantic broker supporting QoS 1 acks, retained messages,
    Last Will & Testament (LWT), stale-message rejection, and fault injection.
    """

    def __init__(self, stale_ttl_sec: float = 15.0) -> None:
        self.online: bool = True
        self.stale_ttl_sec = stale_ttl_sec
        self._subscribers: Dict[str, List[Callable[[MqttMessage], None]]] = {}
        self._retained: Dict[str, MqttMessage] = {}
        self._lwt_messages: Dict[str, MqttMessage] = {}
        self._message_log: List[MqttMessage] = []
        self._ack_count: int = 0
        self._dropped_count: int = 0
        self._stale_rejected_count: int = 0

    def register_lwt(self, node_id: str, topic: str, payload: Dict[str, Any], qos: int = 1) -> None:
        """Register Last Will & Testament message published if `node_id` disconnects unexpectedly."""
        self._lwt_messages[node_id] = MqttMessage(
            topic=topic,
            payload=payload,
            qos=qos,
            retained=True,
            sender_node=node_id,
        )

    def subscribe(self, topic_filter: str, callback: Callable[[MqttMessage], None]) -> None:
        self._subscribers.setdefault(topic_filter, []).append(callback)
        # Deliver retained messages immediately if online
        if self.online:
            for r_topic, r_msg in list(self._retained.items()):
                if mqtt_topic_matches(topic_filter, r_topic):
                    callback(r_msg)

    def publish(
        self,
        topic: str,
        payload: Dict[str, Any],
        qos: int = 1,
        retained: bool = False,
        sender_node: str = "system",
        now_ts: Optional[float] = None,
    ) -> MqttMessage:
        now = now_ts if now_ts is not None else time.time()
        msg_ts = float(payload.get("sent_at", now))
        ttl = float(payload.get("ttl_sec", self.stale_ttl_sec))

        msg = MqttMessage(
            topic=topic,
            payload=dict(payload),
            qos=qos,
            retained=retained,
            sender_node=sender_node,
            timestamp=now,
        )

        # Reject if broker is down (fault injection)
        if not self.online:
            msg.status = "DROPPED_BROKER_OFFLINE"
            self._dropped_count += 1
            self._record_log(msg)
            return msg

        # Stale-message rejection for timed emergency/preempt messages
        if (now - msg_ts) > ttl:
            msg.status = "REJECTED_STALE"
            self._stale_rejected_count += 1
            self._record_log(msg)
            return msg

        if retained:
            self._retained[topic] = msg

        delivered = 0
        for pattern, callbacks in self._subscribers.items():
            if mqtt_topic_matches(pattern, topic):
                for cb in callbacks:
                    cb(msg)
                    delivered += 1

        if qos == 1 and delivered > 0:
            msg.status = "ACKED"
            self._ack_count += 1
        elif delivered > 0:
            msg.status = "DELIVERED"
        else:
            msg.status = "NO_SUBSCRIBERS"

        self._record_log(msg)
        return msg

    def trigger_lwt(self, node_id: str) -> Optional[MqttMessage]:
        """Publish registered Last Will message for a dead node."""
        lwt = self._lwt_messages.get(node_id)
        if lwt is None:
            return None
        payload = dict(lwt.payload)
        payload["triggered_at"] = round(time.time(), 3)
        return self.publish(
            topic=lwt.topic,
            payload=payload,
            qos=lwt.qos,
            retained=True,
            sender_node=f"{node_id}:LWT",
        )

    def kill_broker(self) -> None:
        self.online = False
        self._record_log(
            MqttMessage(
                topic="corridor/broker/status",
                payload={"status": "OFFLINE", "reason": "Fault injection: broker killed"},
                qos=1,
                retained=True,
                sender_node="broker",
                status="BROKER_DOWN",
            )
        )

    def restore_broker(self) -> None:
        self.online = True
        self.publish(
            topic="corridor/broker/status",
            payload={"status": "ONLINE", "reason": "Broker restored"},
            qos=1,
            retained=True,
            sender_node="broker",
        )

    def get_recent_logs(self, limit: int = 60) -> List[Dict[str, Any]]:
        return [m.to_dict() for m in self._message_log[-limit:][::-1]]

    def stats(self) -> Dict[str, Any]:
        return {
            "online": self.online,
            "total_messages": len(self._message_log),
            "acked_qos1": self._ack_count,
            "dropped_offline": self._dropped_count,
            "stale_rejected": self._stale_rejected_count,
            "retained_topics": list(self._retained.keys()),
        }

    def _record_log(self, msg: MqttMessage) -> None:
        self._message_log.append(msg)
        if len(self._message_log) > 300:
            self._message_log = self._message_log[-300:]
