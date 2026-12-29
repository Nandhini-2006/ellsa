"""Scale-invariant hand openness and per-finger extension calculations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol, Sequence


class LandmarkLike(Protocol):
    x: float
    y: float
    z: float


# MediaPipe hand landmark indices
WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

FINGER_INDICES = {
    "index": (INDEX_MCP, INDEX_PIP, INDEX_TIP),
    "middle": (MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP),
    "ring": (RING_MCP, RING_PIP, RING_TIP),
    "pinky": (PINKY_MCP, PINKY_PIP, PINKY_TIP),
}


@dataclass(frozen=True)
class FingerStates:
    """Boolean extension state for each finger."""

    thumb: bool
    index: bool
    middle: bool
    ring: bool
    pinky: bool


def dist_2d(a: LandmarkLike, b: LandmarkLike) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def compute_palm_scale(landmarks: Sequence[LandmarkLike]) -> float:
    """Estimate palm size for scale-invariant thresholds."""
    wrist = landmarks[WRIST]
    d_mid = dist_2d(wrist, landmarks[MIDDLE_MCP])
    d_idx = dist_2d(wrist, landmarks[INDEX_MCP])
    d_pnk = dist_2d(wrist, landmarks[PINKY_MCP])
    d_knuckle = dist_2d(landmarks[INDEX_MCP], landmarks[PINKY_MCP])
    scale = (d_mid + 0.5 * (d_idx + d_pnk) + d_knuckle) / 3.0
    return max(scale, 1e-4)


def compute_openness(landmarks: Sequence[LandmarkLike]) -> float:
    """Return hand openness in [0.0, 1.0] where 0.0 = fist and 1.0 = open hand."""
    if len(landmarks) < 21:
        raise ValueError(f"Expected 21 hand landmarks, got {len(landmarks)}.")

    wrist = landmarks[WRIST]
    palm_scale = compute_palm_scale(landmarks)

    # Four main fingers: ratio of tip-to-wrist vs mcp-to-wrist distance
    finger_scores = []
    for mcp_i, _pip_i, tip_i in FINGER_INDICES.values():
        mcp_dist = max(dist_2d(wrist, landmarks[mcp_i]), palm_scale * 0.45)
        tip_dist = dist_2d(wrist, landmarks[tip_i])
        ratio = tip_dist / mcp_dist
        # Empirically: curled ~ 0.90-1.15, open ~ 1.75-2.10
        score = _clamp01((ratio - 1.05) / 0.78)
        finger_scores.append(score)

    # Thumb: distance from thumb tip to pinky MCP normalized by palm scale
    thumb_spread = dist_2d(landmarks[THUMB_TIP], landmarks[PINKY_MCP]) / palm_scale
    thumb_score = _clamp01((thumb_spread - 0.62) / 0.60)

    openness = 0.22 * sum(finger_scores) + 0.12 * thumb_score
    return round(_clamp01(openness), 4)


def detect_finger_states(landmarks: Sequence[LandmarkLike]) -> FingerStates:
    """Determine which individual fingers are extended (scale- and orientation-robust)."""
    if len(landmarks) < 21:
        raise ValueError(f"Expected 21 hand landmarks, got {len(landmarks)}.")

    wrist = landmarks[WRIST]
    palm_scale = compute_palm_scale(landmarks)

    extended = {}
    for name, (mcp_i, pip_i, tip_i) in FINGER_INDICES.items():
        d_tip = dist_2d(wrist, landmarks[tip_i])
        d_pip = dist_2d(wrist, landmarks[pip_i])
        d_mcp = dist_2d(wrist, landmarks[mcp_i])
        extended[name] = (d_tip > d_pip + 0.10 * palm_scale) and (d_tip > d_mcp * 1.38)

    # Thumb is extended when its tip is well clear of both the index MCP and pinky MCP
    d_thumb_index = dist_2d(landmarks[THUMB_TIP], landmarks[INDEX_MCP])
    d_thumb_pinky = dist_2d(landmarks[THUMB_TIP], landmarks[PINKY_MCP])
    d_thumb_ip = dist_2d(landmarks[THUMB_TIP], landmarks[THUMB_CMC])
    d_mcp_ip = dist_2d(landmarks[THUMB_IP], landmarks[THUMB_CMC])
    thumb_extended = (
        d_thumb_index > 0.50 * palm_scale
        and d_thumb_pinky > 0.88 * palm_scale
        and d_thumb_ip > d_mcp_ip + 0.08 * palm_scale
    )

    return FingerStates(
        thumb=thumb_extended,
        index=extended["index"],
        middle=extended["middle"],
        ring=extended["ring"],
        pinky=extended["pinky"],
    )
