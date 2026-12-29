"""WebSocket endpoint for real-time webcam frame gesture tracking."""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.schemas.tracking import TrackingResponse
from app.vision.frame_decoder import FrameDecodeError, decode_base64_frame, decode_image_bytes
from app.vision.smoothing import TrackingSmoother

logger = logging.getLogger(__name__)
router = APIRouter(tags=["tracking"])


@router.websocket("/ws/track")
async def track_hand(websocket: WebSocket) -> None:
    """Receive one webcam frame at a time and reply with smoothed tracking JSON.

    Supports both:
    - binary JPEG/PNG frames (lowest overhead)
    - JSON text payloads: {"frame": "<base64 or data URL>", "frame_id": 12}
    """
    await websocket.accept()
    tracker = getattr(websocket.app.state, "hand_tracker", None)
    smoother = TrackingSmoother(
        stability_frames=settings.gesture_stability_frames,
        position_alpha=settings.position_smoothing_alpha,
        openness_alpha=settings.openness_smoothing_alpha,
        no_hand_grace_frames=settings.no_hand_grace_frames,
    )
    frame_counter = 0
    logger.info("WebSocket client connected: %s", websocket.client)

    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break

            frame_counter += 1
            frame_id = frame_counter

            try:
                if "bytes" in message and message["bytes"] is not None:
                    rgb = decode_image_bytes(
                        message["bytes"],
                        max_bytes=settings.max_frame_bytes,
                        max_width=settings.max_frame_width,
                        max_height=settings.max_frame_height,
                    )
                elif "text" in message and message["text"] is not None:
                    payload = json.loads(message["text"])
                    if payload.get("type") == "ping":
                        await websocket.send_json({"type": "pong"})
                        continue
                    if payload.get("type") == "reset":
                        smoother.reset()
                        await websocket.send_json({"type": "reset_ok"})
                        continue
                    if "frame_id" in payload:
                        frame_id = int(payload["frame_id"])
                    rgb = decode_base64_frame(
                        payload.get("frame", ""),
                        max_bytes=settings.max_frame_bytes,
                        max_width=settings.max_frame_width,
                        max_height=settings.max_frame_height,
                    )
                else:
                    continue
            except (FrameDecodeError, json.JSONDecodeError, ValueError) as exc:
                await websocket.send_json(
                    TrackingResponse(
                        frame_id=frame_id,
                        detected=False,
                        error=str(exc),
                    ).model_dump()
                )
                continue

            if tracker is None:
                await websocket.send_json(
                    TrackingResponse(
                        frame_id=frame_id,
                        detected=False,
                        error="Hand tracker is not initialized.",
                    ).model_dump()
                )
                continue

            response = await asyncio.to_thread(
                tracker.process_frame,
                rgb,
                smoother,
                frame_id,
                True,
            )
            await websocket.send_json(response.model_dump())

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected: %s", websocket.client)
    except Exception:
        logger.exception("Unexpected error in /ws/track")
        try:
            await websocket.close(code=1011)
        except Exception:
            pass
