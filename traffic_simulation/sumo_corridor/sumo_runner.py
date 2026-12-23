"""Optional Eclipse SUMO + TraCI live bridge when SUMO is installed on host/container."""
import shutil


def is_sumo_available() -> bool:
    return shutil.which("sumo") is not None


def run_sumo_traci_bridge(sumocfg_path: str = "traffic_simulation/sumo_corridor/corridor.sumocfg") -> None:
    if not is_sumo_available():
        raise RuntimeError(
            "Eclipse SUMO binary (`sumo`) not found in PATH. Using built-in BengaluruCorridorSimulator instead."
        )
    import traci  # type: ignore

    traci.start(["sumo", "-c", sumocfg_path, "--step-length", "0.5"])
    try:
        for _ in range(400):
            traci.simulationStep()
            for vid in traci.vehicle.getIDList():
                if traci.vehicle.getTypeID(vid) == "ambulance":
                    # Override downstream TLS phase via TraCI
                    pass
    finally:
        traci.close()
