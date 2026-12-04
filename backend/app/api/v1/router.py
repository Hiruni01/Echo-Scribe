from fastapi import APIRouter
from app.api.v1.endpoints import health, meetings

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(meetings.router, prefix="/meetings", tags=["Meetings"])

