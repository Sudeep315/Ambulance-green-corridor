"""Pydantic v2 request and response schemas for SMART CORRIDOR AI."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class SimulationConfigRequest(BaseModel):
    speed_multiplier: Optional[float] = Field(None, ge=0.25, le=5.0)
    traffic_density_level: Optional[float] = Field(None, ge=0.1, le=1.0)
    control_policy: Optional[str] = Field(None, pattern="^(fixed|rl_only|rl_corridor)$")


class DispatchAmbulanceRequest(BaseModel):
    axis: str = Field("NS", pattern="^(NS|EW)$")
    junction_code: Optional[str] = Field(None, pattern="^J[1-3]$")
    priority_level: int = Field(1, ge=1, le=3)


class DetectionConfigRequest(BaseModel):
    confidence_threshold: Optional[float] = Field(None, ge=0.25, le=0.98)
    confirm_n: Optional[int] = Field(None, ge=1, le=10)
    confirm_m: Optional[int] = Field(None, ge=1, le=15)
    enable_siren_fusion: Optional[bool] = None


class JunctionPhaseOverrideRequest(BaseModel):
    phase: str = Field(..., pattern="^(PHASE_A|PHASE_B)$")
    reason: str = "Manual operator command"


class FaultInjectionRequest(BaseModel):
    junction_code: Optional[str] = Field(None, pattern="^J[1-3]$")
