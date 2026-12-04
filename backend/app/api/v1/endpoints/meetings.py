import uuid
from pathlib import Path
import aiofiles
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.models.meeting import MeetingSession
from app.schemas.meeting import MeetingDetailResponse, MeetingUploadResponse
from app.services.transcription import process_meeting_audio

router = APIRouter()

UPLOAD_DIR = Path("/app/uploads")
ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".webm"}


@router.post(
    "/upload",
    response_model=MeetingUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_meeting_audio(
    background_tasks: BackgroundTasks,
    title: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> MeetingSession:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{suffix}'. Allowed: {ALLOWED_EXTENSIONS}",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    meeting_id = uuid.uuid4()
    saved_path = UPLOAD_DIR / f"{meeting_id}{suffix}"

    async with aiofiles.open(saved_path, "wb") as out_file:
        while content := await file.read(1024 * 1024):  # 1 MB chunks
            await out_file.write(content)

    meeting = MeetingSession(
        id=meeting_id,
        title=title,
        file_path=str(saved_path),
        status="pending",
    )
    db.add(meeting)
    await db.commit()
    await db.refresh(meeting)

    # Trigger background Faster-Whisper transcription
    background_tasks.add_task(process_meeting_audio, meeting.id)

    return meeting


@router.get("/{meeting_id}", response_model=MeetingDetailResponse)
async def get_meeting_details(
    meeting_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> MeetingSession:
    stmt = (
        select(MeetingSession)
        .options(selectinload(MeetingSession.chunks))
        .where(MeetingSession.id == meeting_id)
    )
    result = await db.execute(stmt)
    meeting = result.scalar_one_or_none()

    if not meeting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting session not found",
        )

    return meeting