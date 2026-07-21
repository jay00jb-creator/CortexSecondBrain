from fastapi import APIRouter

from app.modules.agents.router import router as agents_router
from app.modules.aiconfig.router import router as aiconfig_router
from app.modules.chat.router import router as chat_router
from app.modules.enrichment.router import router as enrichment_router
from app.modules.identity.router import router as identity_router
from app.modules.ingestion.router import router as ingestion_router
from app.modules.notes.router import router as notes_router
from app.modules.search.router import router as search_router

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(identity_router)
api_v1.include_router(notes_router)
api_v1.include_router(ingestion_router)
api_v1.include_router(enrichment_router)
api_v1.include_router(search_router)
api_v1.include_router(chat_router)
api_v1.include_router(aiconfig_router)
api_v1.include_router(agents_router)
