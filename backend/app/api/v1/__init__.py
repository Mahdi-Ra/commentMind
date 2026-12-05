from fastapi import APIRouter
from app.api.v1 import admin, auth, sites, comments, knowledge, widget, billing, search_console, shopify, feedback, leads, knowledge_gaps, inbox, brand_voice, conversation_intelligence

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(admin.router)
router.include_router(sites.router)
router.include_router(comments.router)
router.include_router(knowledge.router)
router.include_router(widget.router)
router.include_router(billing.router)
router.include_router(search_console.router)
router.include_router(shopify.router)
router.include_router(feedback.router)
router.include_router(leads.router)
router.include_router(knowledge_gaps.router)
router.include_router(inbox.router)
router.include_router(brand_voice.router)
router.include_router(conversation_intelligence.router)
