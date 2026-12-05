from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.v1.deps import get_customer_user
from app.core.database import get_db
from app.models.comment import Comment
from app.models.site import Site
from app.models.user import User
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/inbox", tags=["Smart Inbox"])
WORKFLOW = {"new","unanswered","ai_suggested","needs_review","auto_answered","answered","escalated","resolved","dismissed"}
TRANSITIONS = {"new": WORKFLOW-{"new"}, "unanswered": WORKFLOW-{"unanswered"}, "ai_suggested": WORKFLOW-{"ai_suggested"}, "needs_review": WORKFLOW-{"needs_review"}, "auto_answered": {"resolved","escalated"}, "answered": {"resolved","escalated"}, "escalated": {"answered","resolved","dismissed"}, "resolved": {"unanswered","needs_review"}, "dismissed": {"new"}}
class InboxOut(BaseModel):
    id:str; site_id:str; site_name:str; content:str; author_name:str|None; status:str; workflow_status:str; intent:str|None; sentiment:str|None; reply_confidence:float|None; automation_decision:str|None; created_at:datetime
class InboxUpdate(BaseModel): workflow_status:str|None=Field(None, pattern="^(new|unanswered|ai_suggested|needs_review|auto_answered|answered|escalated|resolved|dismissed)$"); internal_note:str|None=Field(None,max_length=4000)
class BulkIn(BaseModel): comment_ids:list[str]=Field(min_length=1,max_length=100); workflow_status:str=Field(pattern="^(resolved|dismissed|escalated)$")
def out(c,s): return InboxOut(id=c.id,site_id=s.id,site_name=s.name,content=c.content,author_name=c.author_name,status=c.status,workflow_status=c.workflow_status,intent=c.intent,sentiment=c.sentiment,reply_confidence=c.reply_confidence,automation_decision=c.automation_decision,created_at=c.created_at)
@router.get("/comments",response_model=list[InboxOut])
async def list_inbox(view:str|None=None, search:str|None=None, workflow_status:str|None=None, intent:str|None=None, sentiment:str|None=None, page:int=Query(1,ge=1), limit:int=Query(25,ge=1,le=100), db:AsyncSession=Depends(get_db), current_user:User=Depends(get_customer_user)):
    q=select(Comment,Site).join(Site,Site.id==Comment.site_id).where(Site.owner_id==current_user.id)
    if search: q=q.where(or_(Comment.content.ilike(f"%{search[:120]}%"),Comment.author_name.ilike(f"%{search[:120]}%")))
    if workflow_status: q=q.where(Comment.workflow_status==workflow_status)
    if intent:q=q.where(Comment.intent==intent)
    if sentiment:q=q.where(Comment.sentiment==sentiment)
    if view=="spam":q=q.where(Comment.status=="spam")
    elif view=="leads": q=q.where(Comment.intent.in_(["purchase_intent","pricing_inquiry","contact_request"]))
    elif view=="complaints":q=q.where(Comment.intent.in_(["complaint","order_issue"]))
    elif view=="needs_review":q=q.where(Comment.workflow_status.in_(["needs_review","escalated"]))
    elif view=="unanswered":q=q.where(Comment.workflow_status.in_(["new","unanswered"]))
    elif view=="ai_suggested":q=q.where(Comment.workflow_status=="ai_suggested")
    elif view=="auto_answered":q=q.where(Comment.workflow_status=="auto_answered")
    elif view=="resolved":q=q.where(Comment.workflow_status=="resolved")
    rows=(await db.execute(q.order_by(desc(Comment.created_at)).offset((page-1)*limit).limit(limit))).all();return[out(c,s) for c,s in rows]
@router.patch("/comments/{comment_id}",response_model=InboxOut)
async def update(comment_id:str,payload:InboxUpdate,db:AsyncSession=Depends(get_db),current_user:User=Depends(get_customer_user)):
    row=(await db.execute(select(Comment,Site).join(Site,Site.id==Comment.site_id).where(Comment.id==comment_id,Site.owner_id==current_user.id))).one_or_none()
    if not row:raise HTTPException(status_code=404,detail="Comment not found")
    c,s=row
    if payload.workflow_status and payload.workflow_status!=c.workflow_status:
        if payload.workflow_status not in TRANSITIONS[c.workflow_status]:raise HTTPException(status_code=400,detail="Invalid workflow transition")
        c.workflow_status=payload.workflow_status
    if payload.internal_note is not None:c.internal_note=payload.internal_note.strip() or None
    await write_audit_log(db,action="inbox.updated",actor_id=current_user.id,site_id=s.id,target_type="comment",target_id=c.id,metadata={"workflow_status":c.workflow_status});await db.flush();return out(c,s)
@router.post("/comments/bulk",response_model=list[InboxOut])
async def bulk(payload:BulkIn,db:AsyncSession=Depends(get_db),current_user:User=Depends(get_customer_user)):
    rows=(await db.execute(select(Comment,Site).join(Site,Site.id==Comment.site_id).where(Comment.id.in_(payload.comment_ids),Site.owner_id==current_user.id))).all()
    for c,s in rows:
        if payload.workflow_status in TRANSITIONS[c.workflow_status]:c.workflow_status=payload.workflow_status
    await db.flush();return[out(c,s) for c,s in rows]
