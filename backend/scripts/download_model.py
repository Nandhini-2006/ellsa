"""Download the official MediaPipe Hand Landmarker task model."""

from __future__ import annotations

import hashlib
import pathlib
import sys
import urllib.error
import urllib.request

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)
BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent
MODEL_PATH = BACKEND_DIR / "models" / "hand_landmarker.task"


def download_model(force: bool = False) -> pathlib.Path:
    """Ensure hand_landmarker.task exists in backend/models/."""
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.exists() and MODEL_PATH.stat().st_size > 1_000_000 and not force:
        print(f"Model already present: {MODEL_PATH} ({MODEL_PATH.stat().st_size:,} bytes)")
        return MODEL_PATH

    print(f"Downloading MediaPipe Hand Landmarker model from:\n  {MODEL_URL}")
    temp_path = MODEL_PATH.with_suffix(".task.part")
    try:
        req = urllib.request.Request(
            MODEL_URL,
            headers={"User-Agent": "DragonGestureController/1.0"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp, temp_path.open("wb") as out:
            total = int(resp.headers.get("Content-Length", "0"))
            downloaded = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if total > 0:
                    pct = downloaded * 100.0 / total
                    print(f"\r  Progress: {downloaded:,}/{total:,} bytes ({pct:.1f}%)", end="", flush=True)
        print()
        if temp_path.stat().st_size < 1_000_000:
            raise RuntimeError(
                f"Downloaded file is unexpectedly small ({temp_path.stat().st_size} bytes)."
            )
        temp_path.replace(MODEL_PATH)
    except urllib.error.URLError as exc:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise RuntimeError(f"Failed to download model: {exc}") from exc

    digest = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()[:16]
    print(f"Saved {MODEL_PATH} ({MODEL_PATH.stat().st_size:,} bytes, sha256:{digest}...)")
    return MODEL_PATH


if __name__ == "__main__":
    force_flag = "--force" in sys.argv[1:]
    download_model(force=force_flag)
