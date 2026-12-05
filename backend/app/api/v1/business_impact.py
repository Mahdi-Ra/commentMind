from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_customer_user
from app.core.database import get_db
from app.models.user import User
from app.services.business_impact_service import build_business_impact

router = APIRouter(prefix="/business-impact", tags=["Business Impact"])


@router.get("")
async def business_impact(days: int = Query(30, ge=7, le=90), db: AsyncSession = Depends(get_db), current_user: User = Depends(get_customer_user)):
    if days not in {7, 30, 90}:
        raise HTTPException(status_code=400, detail="Use a 7, 30, or 90 day period")
    return await build_business_impact(db, current_user.id, current_user.manual_comment_handling_seconds, days)
