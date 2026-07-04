from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.schemas.items import ItemDetail, ItemListResponse
from app.services.items import get_item_detail, list_items

router = APIRouter(prefix="/items", tags=["items"])
SESSION_DEPENDENCY = Depends(get_session)


@router.get("", response_model=ItemListResponse)
async def get_items(
    status_filter: str | None = Query(default=None, alias="status"),
    session: AsyncSession = SESSION_DEPENDENCY,
) -> ItemListResponse:
    return ItemListResponse(items=await list_items(session, status=status_filter))


@router.get("/{item_id}", response_model=ItemDetail)
async def get_item(item_id: UUID, session: AsyncSession = SESSION_DEPENDENCY) -> ItemDetail:
    item = await get_item_detail(session, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return item
