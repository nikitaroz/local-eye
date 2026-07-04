from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_session
from app.schemas.ask import AskRequest, AskResponse
from app.services.ask import answer_question

router = APIRouter(tags=["ask"])
SESSION_DEPENDENCY = Depends(get_session)


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest, session: AsyncSession = SESSION_DEPENDENCY) -> AskResponse:
    return await answer_question(session, request.question, get_settings())
