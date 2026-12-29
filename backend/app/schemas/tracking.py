"""Tracking payload and health check schemas."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

GestureLabel = Literal[
    "none",
    "open_hand",
    "closing",
    "fist",
    "victory",
    "index",
    "thumbs_up",
]


class HandPosition(BaseModel):
    """Normalized mirrored hand anchor coordinates in [0, 1] x [0, 1]."""

    x: float = Field(0.5, ge=0.0, le=1.0, description="Horizontal position (0=left, 1=right)")
    y: float = Field(0.5, ge=0.0, le=1.0, description="Vertical position (0=top, 1=bottom)")
    z: float = Field(0.0, description="Relative depth from MediaPipe")


class TrackingResponse(BaseModel):
    """Single-frame tracking result returned to the frontend over WebSocket."""

    frame_id: int = 0
    detected: bool = False
    position: HandPosition = Field(default_factory=HandPosition)
    gesture: GestureLabel = "none"
    raw_gesture: GestureLabel = "none"
    openness: float = Field(1.0, ge=0.0, le=1.0, description="0 = full fist, 1 = open hand")
    fire_intensity: float = Field(0.0, ge=0.0, le=1.0, description="0 = no fire, 1 = full flame")
    handedness: Optional[str] = None
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    processing_ms: float = 0.0
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response for backend readiness."""

    status: str
    version: str
    model_loaded: bool
    model_path: str
    dragon_glb_present: bool
    nvidia_configured: bool = False
    nvidia_default_model: str = ""


class NvidiaChatRequest(BaseModel):
    """Request payload for optional NVIDIA Integrate API chat completions."""

    prompt: str = Field(..., min_length=1, max_length=16000)
    model: Optional[str] = None
    temperature: float = Field(0.7, ge=0.0, le=2.0)
    top_p: float = Field(0.95, ge=0.0, le=1.0)
    max_tokens: int = Field(1024, ge=1, le=16384)
    enable_thinking: bool = True


class NvidiaChatResponse(BaseModel):
    """Response payload from an NVIDIA Integrate API model call."""

    model: str
    content: str
    reasoning_content: Optional[str] = None
