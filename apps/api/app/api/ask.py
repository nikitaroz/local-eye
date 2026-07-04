import httpx
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_session
from app.schemas.ask import AskRequest, AskResponse, AskWarmupResponse
from app.services.ask import answer_question

router = APIRouter(tags=["ask"])
SESSION_DEPENDENCY = Depends(get_session)


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest, session: AsyncSession = SESSION_DEPENDENCY) -> AskResponse:
    return await answer_question(session, request.question, get_settings())


@router.post("/ask/warmup", response_model=AskWarmupResponse)
async def warmup() -> AskWarmupResponse:
    """Preload the local Ask model so the first real question skips model-load latency."""
    settings = get_settings()
    provider = (settings.ask_ai_provider or settings.ai_provider).lower().strip()
    if provider != "ollama":
        return AskWarmupResponse(provider=provider, model=None, ready=True)

    model = settings.ollama_ask_model or settings.ollama_generation_model
    try:
        async with httpx.AsyncClient(
            base_url=settings.ollama_base_url.rstrip("/"), timeout=httpx.Timeout(20.0)
        ) as client:
            response = await client.post(
                "/api/generate",
                json={"model": model, "prompt": "", "stream": False, "keep_alive": "30m"},
            )
            response.raise_for_status()
        return AskWarmupResponse(provider=provider, model=model, ready=True)
    except Exception:
        return AskWarmupResponse(provider=provider, model=model, ready=False)
