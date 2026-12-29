"""Health, readiness, and optional NVIDIA Integrate API endpoints."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException, Request

from app.core.config import settings
from app.schemas.tracking import HealthResponse, NvidiaChatRequest, NvidiaChatResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request) -> HealthResponse:
    tracker = getattr(request.app.state, "hand_tracker", None)
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        model_loaded=bool(tracker and tracker.is_ready),
        model_path=str(settings.hand_landmarker_model_path),
        dragon_glb_present=settings.dragon_glb_path.exists(),
        nvidia_configured=bool(settings.nvidia_api_key),
        nvidia_default_model=settings.nvidia_model,
    )


def _nvidia_headers() -> dict[str, str]:
    if not settings.nvidia_api_key:
        raise HTTPException(
            status_code=503,
            detail="DRAGON_NVIDIA_API_KEY is not configured in backend/.env.",
        )
    return {
        "Authorization": f"Bearer {settings.nvidia_api_key}",
        "Content-Type": "application/json",
    }


@router.get("/nvidia/models")
async def list_nvidia_models() -> dict:
    """Return available models from the configured NVIDIA Integrate endpoint."""
    url = f"{settings.nvidia_base_url.rstrip('/')}/models"
    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            resp = await client.get(url, headers=_nvidia_headers())
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"NVIDIA API error: {exc}") from exc
    payload = resp.json()
    ids = sorted(item.get("id", "") for item in payload.get("data", []) if item.get("id"))
    nvidia_ids = [mid for mid in ids if mid.startswith("nvidia/")]
    return {
        "default_model": settings.nvidia_model,
        "total_count": len(ids),
        "nvidia_count": len(nvidia_ids),
        "nvidia_models": nvidia_ids,
        "all_models": ids,
    }


@router.post("/nvidia/chat", response_model=NvidiaChatResponse)
async def nvidia_chat(body: NvidiaChatRequest) -> NvidiaChatResponse:
    """Run a chat completion using any available NVIDIA Integrate model."""
    url = f"{settings.nvidia_base_url.rstrip('/')}/chat/completions"
    model = body.model or settings.nvidia_model
    req_payload: dict = {
        "model": model,
        "messages": [{"role": "user", "content": body.prompt}],
        "temperature": body.temperature,
        "top_p": body.top_p,
        "max_tokens": body.max_tokens,
        "stream": False,
    }
    if body.enable_thinking:
        req_payload["chat_template_kwargs"] = {"enable_thinking": True}

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.post(url, headers=_nvidia_headers(), json=req_payload)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"NVIDIA API error: {exc}") from exc

    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        raise HTTPException(status_code=502, detail="NVIDIA API returned no choices.")
    message = choices[0].get("message") or {}
    return NvidiaChatResponse(
        model=model,
        content=message.get("content") or "",
        reasoning_content=message.get("reasoning_content"),
    )
