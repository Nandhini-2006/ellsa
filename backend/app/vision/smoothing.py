"""Temporal smoothing, stability debouncing, and hand-drop grace logic."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.tracking import GestureLabel, HandPosition
from app.vision.gestures import NON_FIRE_GESTURES, compute_fire_intensity


@dataclass
class SmoothedTracking:
    """Output state produced after smoothing and gesture stability filtering."""

    detected: bool
    position: HandPosition
    gesture: GestureLabel
    raw_gesture: GestureLabel
    openness: float
    fire_intensity: float
    handedness: str | None
    confidence: float


class TrackingSmoother:
    """EMA smoothing for position/openness plus multi-frame gesture stability."""

    def __init__(
        self,
        stability_frames: int = 4,
        position_alpha: float = 0.28,
        openness_alpha: float = 0.30,
        no_hand_grace_frames: int = 5,
    ) -> None:
        self.stability_frames = max(1, stability_frames)
        self.position_alpha = max(0.01, min(1.0, position_alpha))
        self.openness_alpha = max(0.01, min(1.0, openness_alpha))
        self.no_hand_grace_frames = max(0, no_hand_grace_frames)

        self._pos = HandPosition(x=0.5, y=0.5, z=0.0)
        self._openness = 1.0
        self._fire_intensity = 0.0

        self._stable_gesture: GestureLabel = "none"
        self._candidate_gesture: GestureLabel = "none"
        self._candidate_count = 0
        # Start past grace window so initial empty frames report detected=False
        self._missed_frames = self.no_hand_grace_frames + 1
        self._last_handedness: str | None = None
        self._last_confidence = 0.0

    def reset(self) -> None:
        self._pos = HandPosition(x=0.5, y=0.5, z=0.0)
        self._openness = 1.0
        self._fire_intensity = 0.0
        self._stable_gesture = "none"
        self._candidate_gesture = "none"
        self._candidate_count = 0
        self._missed_frames = self.no_hand_grace_frames + 1
        self._last_handedness = None
        self._last_confidence = 0.0

    def _update_stable_gesture(self, raw_gesture: GestureLabel) -> GestureLabel:
        if raw_gesture == self._stable_gesture:
            self._candidate_gesture = raw_gesture
            self._candidate_count = 0
            return self._stable_gesture

        if raw_gesture == self._candidate_gesture:
            self._candidate_count += 1
        else:
            self._candidate_gesture = raw_gesture
            self._candidate_count = 1

        if self._candidate_count >= self.stability_frames:
            self._stable_gesture = raw_gesture
            self._candidate_count = 0

        return self._stable_gesture

    def update_no_hand(self) -> SmoothedTracking:
        """Advance state when no hand is detected in the current frame."""
        self._missed_frames += 1
        if self._missed_frames > self.no_hand_grace_frames:
            self._stable_gesture = "none"
            self._candidate_gesture = "none"
            self._candidate_count = 0
            self._last_handedness = None
            self._last_confidence = 0.0
            # Fade fire smoothly toward 0 and drift openness toward calm open (1.0)
            self._fire_intensity *= 0.72
            if self._fire_intensity < 0.01:
                self._fire_intensity = 0.0
            self._openness += 0.15 * (1.0 - self._openness)
            return SmoothedTracking(
                detected=False,
                position=self._pos.model_copy(),
                gesture="none",
                raw_gesture="none",
                openness=round(self._openness, 4),
                fire_intensity=round(self._fire_intensity, 4),
                handedness=None,
                confidence=0.0,
            )

        # Within grace window: keep pose alive briefly while softening fire
        self._fire_intensity *= 0.85
        return SmoothedTracking(
            detected=True,
            position=self._pos.model_copy(),
            gesture=self._stable_gesture,
            raw_gesture="none",
            openness=round(self._openness, 4),
            fire_intensity=round(self._fire_intensity, 4),
            handedness=self._last_handedness,
            confidence=self._last_confidence,
        )

    def update(
        self,
        raw_position: HandPosition,
        raw_gesture: GestureLabel,
        raw_openness: float,
        handedness: str | None = None,
        confidence: float = 1.0,
    ) -> SmoothedTracking:
        """Update smoother with a valid detected hand measurement."""
        was_absent = self._missed_frames > self.no_hand_grace_frames
        self._missed_frames = 0
        self._last_handedness = handedness
        self._last_confidence = max(0.0, min(1.0, confidence))

        alpha_p = 0.65 if was_absent else self.position_alpha
        self._pos = HandPosition(
            x=round(max(0.0, min(1.0, self._pos.x + alpha_p * (raw_position.x - self._pos.x))), 4),
            y=round(max(0.0, min(1.0, self._pos.y + alpha_p * (raw_position.y - self._pos.y))), 4),
            z=round(self._pos.z + alpha_p * (raw_position.z - self._pos.z), 4),
        )

        self._openness = max(
            0.0,
            min(1.0, self._openness + self.openness_alpha * (raw_openness - self._openness)),
        )

        stable = self._update_stable_gesture(raw_gesture)

        # Never let non-fire gestures emit closing-hand fire, even during transition
        if stable in NON_FIRE_GESTURES or raw_gesture in ("victory", "index", "thumbs_up"):
            target_fire = 0.0
            fade_alpha = 0.45
        else:
            target_fire = compute_fire_intensity(stable, self._openness)
            fade_alpha = 0.32 if target_fire > self._fire_intensity else 0.25

        self._fire_intensity += fade_alpha * (target_fire - self._fire_intensity)
        if self._fire_intensity < 0.005:
            self._fire_intensity = 0.0

        return SmoothedTracking(
            detected=True,
            position=self._pos.model_copy(),
            gesture=stable,
            raw_gesture=raw_gesture,
            openness=round(self._openness, 4),
            fire_intensity=round(max(0.0, min(1.0, self._fire_intensity)), 4),
            handedness=handedness,
            confidence=round(self._last_confidence, 4),
        )
