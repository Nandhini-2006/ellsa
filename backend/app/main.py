"""FastAPI application factory for Dragon Gesture Tracking."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.tracking_ws import router as tracking_ws_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.vision.hand_tracker import HandTracker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    tracker = HandTracker(
        model_path=settings.hand_landmarker_model_path,
        min_detection_confidence=settings.min_hand_detection_confidence,
        min_presence_confidence=settings.min_hand_presence_confidence,
        min_tracking_confidence=settings.min_tracking_confidence,
    )
    app.state.hand_tracker = tracker
    yield
    logger.info("Shutting down %s", settings.app_name)
    tracker.close()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    app.include_router(tracking_ws_router)
    return app


app = create_app()
