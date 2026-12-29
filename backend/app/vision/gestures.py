"""Rule-based hand gesture classification with strict fire-gesture isolation."""

from __future__ import annotations

from typing import Sequence

from app.schemas.tracking import GestureLabel
from app.vision.openness import (
    INDEX_TIP,
    MIDDLE_TIP,
    THUMB_MCP,
    THUMB_TIP,
    LandmarkLike,
    compute_openness,
    compute_palm_scale,
    detect_finger_states,
    dist_2d,
)

# Gestures that must NEVER trigger closing-hand fire
NON_FIRE_GESTURES = frozenset({"none", "victory", "index", "thumbs_up"})


def classify_gesture(
    landmarks: Sequence[LandmarkLike],
    openness: float | None = None,
) -> tuple[GestureLabel, float]:
    """Classify a single hand's landmarks into (gesture_label, openness).

    Distinct command gestures (victory, index, thumbs_up) are evaluated BEFORE
    openness-based states so they can never be misread as a closing hand.
    """
    if len(landmarks) < 21:
        raise ValueError(f"Expected 21 hand landmarks, got {len(landmarks)}.")

    open_val = compute_openness(landmarks) if openness is None else openness
    states = detect_finger_states(landmarks)
    palm_scale = compute_palm_scale(landmarks)

    # 1. Victory: index + middle extended, ring + pinky curled, tips separated
    if states.index and states.middle and not states.ring and not states.pinky:
        tip_gap = dist_2d(landmarks[INDEX_TIP], landmarks[MIDDLE_TIP])
        if tip_gap >= 0.25 * palm_scale:
            return "victory", open_val

    # 2. Index finger only: index extended, middle + ring + pinky curled
    if states.index and not states.middle and not states.ring and not states.pinky:
        return "index", open_val

    # 3. Thumbs up: thumb extended pointing upward, all four fingers curled
    if (
        states.thumb
        and not states.index
        and not states.middle
        and not states.ring
        and not states.pinky
    ):
        # Image y increases downward -> smaller y means higher (pointing up)
        vertical_rise = landmarks[THUMB_MCP].y - landmarks[THUMB_TIP].y
        if vertical_rise >= 0.18 * palm_scale:
            return "thumbs_up", open_val

    # 4. Openness-driven states: open_hand -> closing -> fist
    if open_val >= 0.72:
        return "open_hand", open_val
    if open_val <= 0.24:
        return "fist", open_val
    return "closing", open_val


def compute_fire_intensity(gesture: GestureLabel, openness: float) -> float:
    """Compute desired fire breath intensity in [0.0, 1.0].

    - none, victory, index, thumbs_up -> strictly 0.0 (never fires)
    - open_hand -> gentle idle glow (0.08)
    - closing / fist -> ramps steadily up to 1.0 at a full fist (openness = 0.0)
    """
    if gesture in NON_FIRE_GESTURES:
        return 0.0
    if gesture == "open_hand":
        return 0.08

    # Closing/fist ramp: 0.72 -> ~0.12, 0.0 -> 1.0
    clamped = max(0.0, min(1.0, openness))
    ramp = (0.78 - clamped) / 0.78
    ramp = max(0.0, min(1.0, ramp))
    intensity = 0.08 + 0.92 * (ramp ** 1.15)
    return round(min(1.0, max(0.0, intensity)), 4)
