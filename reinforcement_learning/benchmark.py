"""Multi-seed RL Training and Policy Benchmark (Fixed-Time vs RL-Only vs RL + Green Corridor)."""
import json
from pathlib import Path
from typing import Dict, List
import numpy as np

from reinforcement_learning.rl_agent import RLSignalAgent
from traffic_simulation.corridor_sim import BengaluruCorridorSimulator


def train_q_agent(episodes: int = 8, steps_per_episode: int = 240, save_path: str = "reinforcement_learning/models/q_table.npy") -> Dict[str, float]:
    """Train the NumPy Q-Learning traffic signal agent on the Silk Board -> HSR corridor."""
    agent = RLSignalAgent(alpha=0.18, gamma=0.92, epsilon=0.12)
    episode_rewards: List[float] = []

    for ep in range(episodes):
        sim = BengaluruCorridorSimulator(rl_agent=agent, seed=100 + ep)
        sim.set_policy("rl_only")
        total_reward = 0.0

        prev_states = {}
        prev_actions = {}
        prev_wait = {}

        for step_idx in range(steps_per_episode):
            q_metrics = sim._compute_junction_queues()
            for code, ctrl in sim.controllers.items():
                ns_q = q_metrics[code]["ns_queue"]
                ew_q = q_metrics[code]["ew_queue"]
                st = agent.encode_state(ctrl.active_green_direction, ctrl.phase_elapsed_sec, ns_q, ew_q)
                act = agent.select_action(ctrl.active_green_direction, ctrl.phase_elapsed_sec, ns_q, ew_q, explore=True)
                curr_wait = float(ns_q + ew_q)
                if code in prev_states:
                    reward = (prev_wait[code] - curr_wait) - 0.1 * curr_wait
                    agent.update(prev_states[code], prev_actions[code], reward, st)
                    total_reward += reward
                prev_states[code] = st
                prev_actions[code] = act
                prev_wait[code] = curr_wait

            sim.step(0.5)
        episode_rewards.append(round(total_reward, 2))

    agent.save(save_path)
    return {
        "episodes": episodes,
        "final_episode_reward": episode_rewards[-1],
        "mean_reward": round(float(np.mean(episode_rewards)), 2),
        "model_path": save_path,
    }


def run_benchmark(seeds: List[int] = [11, 22, 33], sim_duration_sec: float = 220.0) -> Dict[str, dict]:
    """Compare Fixed-Time, RL-Only, and RL + Green Corridor across multiple random seeds."""
    results = {}
    trained_model = Path("reinforcement_learning/models/q_table.npy")
    agent = RLSignalAgent(q_table_path=str(trained_model) if trained_model.exists() else None)

    for policy in ("fixed", "rl_only", "rl_corridor"):
        amb_travels: List[float] = []
        avg_waits: List[float] = []
        throughputs: List[float] = []

        for s in seeds:
            sim = BengaluruCorridorSimulator(rl_agent=agent, seed=s)
            sim.set_policy(policy)
            amb_dispatched = False
            ticks = int(sim_duration_sec / 0.2)

            for t in range(ticks):
                if t == 25 and not amb_dispatched:
                    sim.dispatch_ambulance(axis="NS", priority_level=1, start_pos_m=20.0)
                    amb_dispatched = True
                sim.step(0.2)

            snap = sim.snapshot()
            if sim.completed_ambulances:
                amb_travels.append(sim.completed_ambulances[-1]["travel_time_sec"])
            else:
                amb_travels.append(sim_duration_sec)
            avg_waits.append(snap["kpis"]["avg_wait_time_sec"])
            throughputs.append(round(snap["kpis"]["total_vehicles_served"] * (3600.0 / sim_duration_sec), 1))

        results[policy] = {
            "policy": policy,
            "seeds": seeds,
            "mean_ambulance_travel_sec": round(float(np.mean(amb_travels)), 2),
            "mean_vehicle_wait_sec": round(float(np.mean(avg_waits)), 2),
            "mean_throughput_vph": round(float(np.mean(throughputs)), 1),
        }

    fixed_amb = results["fixed"]["mean_ambulance_travel_sec"]
    corr_amb = results["rl_corridor"]["mean_ambulance_travel_sec"]
    results["summary"] = {
        "ambulance_delay_saved_sec": round(max(0.0, fixed_amb - corr_amb), 2),
        "ambulance_improvement_pct": round(((fixed_amb - corr_amb) / max(1.0, fixed_amb)) * 100.0, 1),
    }
    return results


if __name__ == "__main__":
    train_info = train_q_agent()
    bench = run_benchmark()
    Path("reports").mkdir(parents=True, exist_ok=True)
    Path("reports/benchmark_results.json").write_text(json.dumps({"training": train_info, "benchmark": bench}, indent=2))
    print(json.dumps({"training": train_info, "benchmark": bench}, indent=2))
