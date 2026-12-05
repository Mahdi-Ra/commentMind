"""Private server-to-server endpoints used by trusted platform plugins."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_site_from_api_key
from app.api.v1.widget import submit_comment_for_site
from app.core.database import get_db
from app.core.rate_limit import check_widget_rate_limit
from app.models.comment import Comment
from app.models.site import Site
from app.schemas.comment import CommentResult, CommentSubmit, PublicationReport
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/plugin", tags=["Plugin Integration"])


@router.post("/comment", response_model=CommentResult)
async def submit_plugin_comment(
    payload: CommentSubmit,
    request: Request,
    wait: bool = Query(False, description="Process synchronously before returning"),
    db: AsyncSession = Depends(get_db),
    site: Site = Depends(get_site_from_api_key),
):
    await check_widget_rate_limit(site.id, request.client.host if request.client else "unknown")
    return await submit_comment_for_site(payload, wait, db, site)


@router.post("/comments/{comment_id}/publication", status_code=status.HTTP_204_NO_CONTENT)
async def report_publication(
    comment_id: str,
    payload: PublicationReport,
    db: AsyncSession = Depends(get_db),
    site: Site = Depends(get_site_from_api_key),
):
    comment = await db.scalar(select(Comment).where(Comment.id == comment_id, Comment.site_id == site.id))
    if not comment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    comment.publication_state = payload.state
    comment.reply_sent = payload.state == "published"
    comment.reply_sent_at = now if comment.reply_sent else None
    if payload.state == "published":
        comment.status = "replied"
        comment.workflow_status = "auto_answered"
    await write_audit_log(
        db,
        action=f"comment.publication_{payload.state}",
        site_id=site.id,
        target_type="comment",
        target_id=comment.id,
        metadata={"external_reply_id": payload.external_reply_id},
    )
