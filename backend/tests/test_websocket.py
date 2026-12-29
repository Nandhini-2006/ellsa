"""Integration tests for FastAPI health endpoint and /ws/track WebSocket."""

from __future__ import annotations

import base64

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app


def _make_blank_jpeg(width: int = 160, height: int = 120) -> bytes:
    img = np.zeros((height, width, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    assert ok
    return encoded.tobytes()


def test_health_endpoint():
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert "model_loaded" in body
        assert "dragon_glb_present" in body


def test_websocket_binary_frame_roundtrip():
    jpeg = _make_blank_jpeg()
    with TestClient(app) as client:
        with client.websocket_connect("/ws/track") as ws:
            ws.send_bytes(jpeg)
            reply = ws.receive_json()
            assert reply["frame_id"] == 1
            assert reply["detected"] is False
            assert reply["gesture"] == "none"
            assert "position" in reply
            assert "openness" in reply
            assert "fire_intensity" in reply
            assert 0.0 <= reply["openness"] <= 1.0
            assert 0.0 <= reply["fire_intensity"] <= 1.0


def test_websocket_base64_and_invalid_frame():
    jpeg = _make_blank_jpeg()
    b64 = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
    with TestClient(app) as client:
        with client.websocket_connect("/ws/track") as ws:
            ws.send_json({"frame": b64, "frame_id": 7})
            ok_reply = ws.receive_json()
            assert ok_reply["frame_id"] == 7
            assert "gesture" in ok_reply

            ws.send_bytes(b"not-a-valid-image")
            err_reply = ws.receive_json()
            assert err_reply["error"] is not None
            assert err_reply["detected"] is False
