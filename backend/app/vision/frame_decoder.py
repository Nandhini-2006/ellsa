"""Decode compact webcam frames (binary JPEG/PNG or base64 data URL)."""

from __future__ import annotations

import base64
import binascii
from typing import Optional

import cv2
import numpy as np


class FrameDecodeError(ValueError):
    """Raised when an incoming WebSocket frame cannot be decoded."""


def decode_image_bytes(
    data: bytes,
    max_bytes: int = 512_000,
    max_width: int = 640,
    max_height: int = 480,
) -> np.ndarray:
    """Decode raw JPEG/PNG bytes into a contiguous RGB uint8 ndarray."""
    if not data:
        raise FrameDecodeError("Empty frame payload.")
    if len(data) > max_bytes:
        raise FrameDecodeError(f"Frame exceeds maximum size ({len(data)} > {max_bytes} bytes).")

    buffer = np.frombuffer(data, dtype=np.uint8)
    bgr = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        raise FrameDecodeError("Failed to decode image bytes.")

    h, w = bgr.shape[:2]
    if w > max_width or h > max_height:
        scale = min(max_width / float(w), max_height / float(h))
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        bgr = cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)

    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return np.ascontiguousarray(rgb)


def decode_base64_frame(
    payload: str,
    max_bytes: int = 512_000,
    max_width: int = 640,
    max_height: int = 480,
) -> np.ndarray:
    """Decode a base64 string (with or without data URL prefix) into an RGB array."""
    if not payload or not isinstance(payload, str):
        raise FrameDecodeError("Empty base64 frame payload.")
    raw_b64: Optional[str] = payload
    if "," in payload and payload.lstrip().startswith("data:"):
        raw_b64 = payload.split(",", 1)[1]
    try:
        data = base64.b64decode(raw_b64, validate=False)
    except (binascii.Error, ValueError) as exc:
        raise FrameDecodeError(f"Invalid base64 image data: {exc}") from exc
    return decode_image_bytes(
        data,
        max_bytes=max_bytes,
        max_width=max_width,
        max_height=max_height,
    )
