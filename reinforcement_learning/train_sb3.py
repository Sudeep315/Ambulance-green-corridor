"""Optional Stable-Baselines3 + SUMO-RL PPO/DQN training script when SUMO is installed."""
import os


def train_with_sumo_rl(net_file: str = "traffic_simulation/sumo_corridor/corridor.net.xml",
                       route_file: str = "traffic_simulation/sumo_corridor/corridor.rou.xml",
                       algo: str = "PPO",
                       total_timesteps: int = 20000) -> None:
    try:
        import sumo_rl  # type: ignore
        from stable_baselines3 import DQN, PPO  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "SUMO-RL and Stable-Baselines3 are optional dependencies. "
            "Install `sumo-rl stable-baselines3 traci` and Eclipse SUMO, or use `reinforcement_learning/benchmark.py`."
        ) from exc

    if not os.path.exists(net_file):
        raise FileNotFoundError(
            f"Missing {net_file}. Generate it from corridor.nod.xml & corridor.edg.xml using `netconvert`."
        )

    env = sumo_rl.SumoEnvironment(
        net_file=net_file,
        route_file=route_file,
        use_gui=False,
        num_seconds=3600,
        single_agent=False,
    )
    model_cls = PPO if algo.upper() == "PPO" else DQN
    model = model_cls("MlpPolicy", env, verbose=1)
    model.learn(total_timesteps=total_timesteps)
    os.makedirs("reinforcement_learning/models", exist_ok=True)
    model.save(f"reinforcement_learning/models/sumo_{algo.lower()}")


if __name__ == "__main__":
    print("Run train_with_sumo_rl() when Eclipse SUMO + sumo-rl + stable-baselines3 are installed.")
