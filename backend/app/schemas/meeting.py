import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class TranscriptChunkResponse(BaseModel):
    id: uuid.UUID
    chunk_index: int
    start_time: float
    end_time: float
    content: str

    model_config = ConfigDict(from_attributes=True)


class MeetingUploadResponse(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MeetingDetailResponse(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    duration_seconds: Optional[int] = None
    full_transcript: Optional[str] = None
    summary: Optional[str] = None
    action_items: Optional[List[Dict[str, Any]]] = None
    key_decisions: Optional[List[str]] = None
    error_message: Optional[str] = None
    created_at: datetime
    chunks: List[TranscriptChunkResponse] = []

    model_config = ConfigDict(from_attributes=True)
    