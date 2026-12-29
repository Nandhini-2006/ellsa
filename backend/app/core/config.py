"""Application configuration using Pydantic Settings."""

from __future__ import annotations

import pathlib
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DEFAULT_MODEL_PATH = BACKEND_ROOT / "models" / "hand_landmarker.task"
DEFAULT_GLB_PATH = BACKEND_ROOT.parent / "frontend" / "public" / "models" / "dragon.glb"


class Settings(BaseSettings):
    """Runtime settings for the FastAPI tracking server."""

    model_config = SettingsConfigDict(
        env_prefix="DRAGON_",
        env_file=str(BACKEND_ROOT / ".env"),
        extra="ignore",
    )

    app_name: str = "Dragon Gesture Tracking API"
    app_version: str = "1.0.0"
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    log_level: str = "INFO"

    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ]
    )

    hand_landmarker_model_path: pathlib.Path = DEFAULT_MODEL_PATH
    dragon_glb_path: pathlib.Path = DEFAULT_GLB_PATH

    max_frame_bytes: int = 512_000  # 512 KB cap for compact webcam frames
    max_frame_width: int = 640
    max_frame_height: int = 480

    min_hand_detection_confidence: float = 0.55
    min_hand_presence_confidence: float = 0.55
    min_tracking_confidence: float = 0.5

    # Temporal stability and smoothing parameters
    gesture_stability_frames: int = 4
    position_smoothing_alpha: float = 0.28
    openness_smoothing_alpha: float = 0.30
    no_hand_grace_frames: int = 5

    # Optional NVIDIA Integrate API configuration (loaded from backend/.env)
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_model: str = "nvidia/nemotron-3-ultra-550b-a55b"
    nvidia_api_key: str = ""


settings = Settings()
