"""Reinforcement Learning (Q-Learning) Traffic Signal Control Agent + Training/Benchmark Utilities."""
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np


class RLSignalAgent:
    """
    Tabular Q-Learning RL agent for adaptive normal-traffic signal control.
    State: (current_phase_idx, elapsed_bucket, ns_queue_bucket, ew_queue_bucket)
    Actions: 0 -> KEEP current phase, 1 -> SWITCH phase (subject to safety min-green & clearance).
    Reward: reduction in total junction waiting time & queue pressure.
    """

    def __init__(
        self,
        alpha: float = 0.15,
        gamma: float = 0.92,
        epsilon: float = 0.08,
        q_table_path: Optional[str] = None,
    ) -> None:
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        # Shape: [2 phases, 4 elapsed buckets, 4 ns queue buckets, 4 ew queue buckets, 2 actions]
        self.q_table = np.zeros((2, 4, 4, 4, 2), dtype=np.float32)
        self._init_prior_policy()
        self.rng = np.random.default_rng(42)

        if q_table_path and Path(q_table_path).exists():
            self.load(q_table_path)

    def _init_prior_policy(self) -> None:
        """Warm-start Q-values with sensible queue-pressure priors before online RL updates."""
        for p in range(2):
            for e in range(4):
                for ns in range(4):
                    for ew in range(4):
                        active_q = ns if p == 0 else ew
                        opp_q = ew if p == 0 else ns
                        # Encourage keeping green if active queue >= opposing queue, switching if opposing is heavier
                        keep_val = (active_q - opp_q) * 0.6 + (0.4 if e < 2 else -0.2)
                        switch_val = (opp_q - active_q) * 0.7 + (0.5 if e >= 2 else -0.5)
                        self.q_table[p, e, ns, ew, 0] = keep_val
                        self.q_table[p, e, ns, ew, 1] = switch_val

    @staticmethod
    def encode_state(
        active_direction: str,
        phase_elapsed_sec: float,
        ns_queue: int,
        ew_queue: int,
    ) -> Tuple[int, int, int, int]:
        p = 0 if active_direction == "NS" else 1
        e = min(3, int(phase_elapsed_sec // 6.0))
        ns_b = min(3, int(ns_queue // 4))
        ew_b = min(3, int(ew_queue // 4))
        return (p, e, ns_b, ew_b)

    def select_action(
        self,
        active_direction: str,
        phase_elapsed_sec: float,
        ns_queue: int,
        ew_queue: int,
        explore: bool = False,
    ) -> int:
        state = self.encode_state(active_direction, phase_elapsed_sec, ns_queue, ew_queue)
        if explore and self.rng.random() < self.epsilon:
            return int(self.rng.integers(0, 2))
        q_vals = self.q_table[state]
        return int(np.argmax(q_vals))

    def update(
        self,
        state: Tuple[int, int, int, int],
        action: int,
        reward: float,
        next_state: Tuple[int, int, int, int],
    ) -> float:
        best_next = float(np.max(self.q_table[next_state]))
        td_target = reward + self.gamma * best_next
        td_error = td_target - float(self.q_table[state][action])
        self.q_table[state][action] += self.alpha * td_error
        return td_error

    def save(self, path: str) -> None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        np.save(str(out), self.q_table)

    def load(self, path: str) -> None:
        arr = np.load(path)
        if arr.shape == self.q_table.shape:
            self.q_table = arr.astype(np.float32)

    def policy_summary(self) -> Dict[str, float]:
        return {
            "states": int(np.prod(self.q_table.shape[:-1])),
            "mean_q": round(float(np.mean(self.q_table)), 4),
            "max_q": round(float(np.max(self.q_table)), 4),
        }
