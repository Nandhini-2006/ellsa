"""Entry point for running the Dragon Gesture Tracking FastAPI server."""

from __future__ import annotations

import uvicorn

from app.core.config import settings


def main() -> None:
    """Start Uvicorn with settings loaded from environment/defaults."""
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        ws_max_size=settings.max_frame_bytes * 2,
    )


if __name__ == "__main__":
    main()
