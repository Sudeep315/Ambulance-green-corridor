"""Configuration management for SMART CORRIDOR AI."""
from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SMART CORRIDOR AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "smart-corridor-ai-dev-secret-key-2026"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'smart_corridor.db').as_posix()}"
    REDIS_URL: str = "redis://localhost:6379/0"
    ENABLE_REDIS: bool = False

    MQTT_MODE: str = "embedded"
    MQTT_BROKER_HOST: str = "localhost"
    MQTT_BROKER_PORT: int = 1883
    MQTT_WS_PORT: int = 9001
    MQTT_KEEPALIVE: int = 30
    MQTT_HEARTBEAT_INTERVAL_SEC: float = 2.0
    MQTT_WATCHDOG_TIMEOUT_SEC: float = 6.0
    MQTT_STALE_MESSAGE_TTL_SEC: float = 15.0

    CV_BACKEND: str = "auto"
    YOLO_MODEL_PATH: str = str(BASE_DIR / "datasets" / "models" / "ambulance_yolov8n.pt")
    CV_CONFIDENCE_THRESHOLD: float = 0.62
    CV_CONFIRM_N: int = 3
    CV_CONFIRM_M: int = 5
    ENABLE_SIREN_FUSION: bool = True

    SIM_BACKEND: str = "native"
    SIM_TICK_MS: int = 200
    SIM_DEFAULT_SPEED: float = 1.0
    SIGNAL_MIN_GREEN_SEC: float = 6.0
    SIGNAL_YELLOW_SEC: float = 2.5
    SIGNAL_ALL_RED_SEC: float = 1.5
    SIGNAL_MAX_PREEMPT_SEC: float = 25.0
    SIGNAL_PREEMPT_COOLDOWN_SEC: float = 4.0

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
