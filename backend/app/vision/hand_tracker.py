"""MediaPipe Tasks Hand Landmarker wrapper."""

from __future__ import annotations

import logging
import pathlib
import threading
import time
from typing import Optional

import numpy as np

from app.schemas.tracking import HandPosition, TrackingResponse
from app.vision.gestures import classify_gesture
from app.vision.openness import MIDDLE_MCP, WRIST
from app.vision.smoothing import TrackingSmoother

logger = logging.getLogger(__name__)


class HandTracker:
    """Thread-safe wrapper around MediaPipe Tasks HandLandmarker."""

    def __init__(
        self,
        model_path: pathlib.Path,
        min_detection_confidence: float = 0.55,
        min_presence_confidence: float = 0.55,
        min_tracking_confidence: float = 0.5,
    ) -> None:
        self.model_path = pathlib.Path(model_path)
        self.min_detection_confidence = min_detection_confidence
        self.min_presence_confidence = min_presence_confidence
        self.min_tracking_confidence = min_tracking_confidence

        self._lock = threading.Lock()
        self._landmarker = None
        self._mp = None
        self.load_error: Optional[str] = None
        self._load_model()

    @property
    def is_ready(self) -> bool:
        return self._landmarker is not None

    def _load_model(self) -> None:
        if not self.model_path.exists():
            self.load_error = (
                f"Hand landmarker model not found at {self.model_path}. "
                "Run: python scripts/download_model.py"
            )
            logger.warning(self.load_error)
            return

        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision as mp_vision

            options = mp_vision.HandLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=str(self.model_path)),
                running_mode=mp_vision.RunningMode.IMAGE,
                num_hands=1,
                min_hand_detection_confidence=self.min_detection_confidence,
                min_hand_presence_confidence=self.min_presence_confidence,
                min_tracking_confidence=self.min_tracking_confidence,
            )
            self._landmarker = mp_vision.HandLandmarker.create_from_options(options)
            self._mp = mp
            self.load_error = None
            logger.info("Loaded MediaPipe HandLandmarker from %s", self.model_path)
        except Exception as exc:
            self.load_error = f"Failed to initialize MediaPipe HandLandmarker: {exc}"
            logger.exception("HandLandmarker initialization failed")
            self._landmarker = None

    def process_frame(
        self,
        rgb_frame: np.ndarray,
        smoother: TrackingSmoother,
        frame_id: int = 0,
        mirror: bool = True,
    ) -> TrackingResponse:
        """Run detection on an RGB frame and return smoothed tracking data."""
        start = time.perf_counter()

        if not self.is_ready or self._mp is None:
            elapsed = (time.perf_counter() - start) * 1000.0
            return TrackingResponse(
                frame_id=frame_id,
                detected=False,
                gesture="none",
                raw_gesture="none",
                openness=1.0,
                fire_intensity=0.0,
                processing_ms=round(elapsed, 2),
                error=self.load_error or "Hand tracker model is not loaded.",
            )

        with self._lock:
            mp_image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb_frame)
            result = self._landmarker.detect(mp_image)

        if not result.hand_landmarks:
            smoothed = smoother.update_no_hand()
            elapsed = (time.perf_counter() - start) * 1000.0
            return TrackingResponse(
                frame_id=frame_id,
                detected=smoothed.detected,
                position=smoothed.position,
                gesture=smoothed.gesture,
                raw_gesture=smoothed.raw_gesture,
                openness=smoothed.openness,
                fire_intensity=smoothed.fire_intensity,
                handedness=smoothed.handedness,
                confidence=smoothed.confidence,
                processing_ms=round(elapsed, 2),
            )

        landmarks = result.hand_landmarks[0]
        raw_gesture, raw_openness = classify_gesture(landmarks)

        # Anchor hand position to palm center (midpoint between wrist and middle MCP)
        cx = 0.5 * (landmarks[WRIST].x + landmarks[MIDDLE_MCP].x)
        cy = 0.5 * (landmarks[WRIST].y + landmarks[MIDDLE_MCP].y)
        cz = 0.5 * (landmarks[WRIST].z + landmarks[MIDDLE_MCP].z)
        if mirror:
            cx = 1.0 - cx

        pos = HandPosition(
            x=max(0.0, min(1.0, cx)),
            y=max(0.0, min(1.0, cy)),
            z=cz,
        )

        handedness: Optional[str] = None
        confidence = 1.0
        if result.handedness and result.handedness[0]:
            cat = result.handedness[0][0]
            handedness = cat.category_name
            confidence = float(cat.score)

        smoothed = smoother.update(
            raw_position=pos,
            raw_gesture=raw_gesture,
            raw_openness=raw_openness,
            handedness=handedness,
            confidence=confidence,
        )
        elapsed = (time.perf_counter() - start) * 1000.0

        return TrackingResponse(
            frame_id=frame_id,
            detected=smoothed.detected,
            position=smoothed.position,
            gesture=smoothed.gesture,
            raw_gesture=smoothed.raw_gesture,
            openness=smoothed.openness,
            fire_intensity=smoothed.fire_intensity,
            handedness=smoothed.handedness,
            confidence=smoothed.confidence,
            processing_ms=round(elapsed, 2),
        )

    def close(self) -> None:
        with self._lock:
            if self._landmarker is not None:
                try:
                    self._landmarker.close()
                except Exception:
                    pass
                self._landmarker = None
