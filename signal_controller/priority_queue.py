"""Deterministic OS-style Emergency Priority Queue for multi-ambulance scheduling."""
from dataclasses import dataclass, field
import heapq
from typing import Dict, List, Optional


@dataclass(order=False)
class EmergencyRequest:
    """Represents an ambulance interrupt request for a traffic junction."""

    ambulance_id: str
    junction_code: str
    approach_direction: str  # "NS" (corridor mainline) | "EW" (cross street)
    lane: str
    eta_seconds: float
    severity: int = 1  # 1 = critical, 2 = high, 3 = standard
    confidence: float = 0.95
    timestamp: float = 0.0
    source: str = "cv_yolo"

    def priority_key(self) -> tuple:
        """Deterministic ordering: lower severity rank, lower ETA, earlier timestamp, ID tie-breaker."""
        return (
            int(self.severity),
            round(float(self.eta_seconds), 2),
            round(float(self.timestamp), 4),
            str(self.ambulance_id),
        )

    def to_dict(self) -> dict:
        return {
            "ambulance_id": self.ambulance_id,
            "junction_code": self.junction_code,
            "approach_direction": self.approach_direction,
            "lane": self.lane,
            "eta_seconds": round(float(self.eta_seconds), 2),
            "severity": int(self.severity),
            "confidence": round(float(self.confidence), 3),
            "timestamp": self.timestamp,
            "source": self.source,
        }


class EmergencyPriorityQueue:
    """Min-heap priority queue with deterministic deduplication and non-flapping active lock."""

    def __init__(self) -> None:
        self._heap: List[tuple] = []
        self._active_requests: Dict[str, EmergencyRequest] = {}
        self._seq = 0

    def push_or_update(self, req: EmergencyRequest) -> None:
        """Insert a new emergency request or update an existing ambulance's ETA/severity."""
        self._active_requests[req.ambulance_id] = req
        self._rebuild_heap()

    def remove(self, ambulance_id: str) -> Optional[EmergencyRequest]:
        """Remove an ambulance once it has cleared the junction."""
        removed = self._active_requests.pop(ambulance_id, None)
        if removed is not None:
            self._rebuild_heap()
        return removed

    def peek(self) -> Optional[EmergencyRequest]:
        """Return the highest-priority pending request without removing it."""
        while self._heap:
            _, _, amb_id = self._heap[0]
            if amb_id in self._active_requests:
                return self._active_requests[amb_id]
            heapq.heappop(self._heap)
        return None

    def get(self, ambulance_id: str) -> Optional[EmergencyRequest]:
        return self._active_requests.get(ambulance_id)

    def list_ordered(self) -> List[EmergencyRequest]:
        """Return all queued requests sorted deterministically by priority_key."""
        return sorted(self._active_requests.values(), key=lambda r: r.priority_key())

    def clear(self) -> None:
        self._heap.clear()
        self._active_requests.clear()

    def __len__(self) -> int:
        return len(self._active_requests)

    def _rebuild_heap(self) -> None:
        self._heap = []
        for req in self._active_requests.values():
            self._seq += 1
            heapq.heappush(self._heap, (req.priority_key(), self._seq, req.ambulance_id))
