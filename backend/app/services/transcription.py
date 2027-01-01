import asyncio
import logging
import uuid
from pathlib import Path
from typing import List, Tuple
from faster_whisper import WhisperModel
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.meeting import MeetingSession, TranscriptChunk
from app.services.embeddings import generate_embeddings_batch

logger = logging.getLogger(__name__)

# Load model once at module level (base + int8 runs fast on CPU)
_whisper_model: WhisperModel | None = None


def get_whisper_model() -> WhisperModel:
    global _whisper_model
    if _whisper_model is None:
        logger.info("Loading Faster-Whisper 'base' model (CPU int8)...")
        _whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
    return _whisper_model


def _run_whisper_sync(file_path: str) -> Tuple[str, int, List[dict]]:
    """Blocking CPU transcription executed inside a thread pool."""
    model = get_whisper_model()
    segments, info = model.transcribe(file_path, beam_size=5, vad_filter=True)

    chunk_records = []
    transcript_parts = []

    for idx, segment in enumerate(segments):
        text = segment.text.strip()
        if not text:
            continue
        transcript_parts.append(text)
        chunk_records.append(
            {
                "chunk_index": idx,
                "start_time": round(segment.start, 2),
                "end_time": round(segment.end, 2),
                "content": text,
            }
        )

    full_text = " ".join(transcript_parts)
    duration = int(round(info.duration))
    return full_text, duration, chunk_records


async def process_meeting_audio(meeting_id: uuid.UUID) -> None:
    """Background task: transcribes audio and saves segments to PostgreSQL."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(MeetingSession).where(MeetingSession.id == meeting_id)
        )
        meeting = result.scalar_one_or_none()
        if not meeting:
            logger.error(f"Meeting {meeting_id} not found for transcription.")
            return

        try:
            meeting.status = "transcribing"
            await db.commit()

            # Offload CPU-bound Whisper inference so FastAPI event loop stays unblocked
            full_text, duration, chunk_records = await asyncio.to_thread(
                _run_whisper_sync, meeting.file_path
            )

            for item in chunk_records:
                db.add(
                    TranscriptChunk(
                        meeting_id=meeting.id,
                        chunk_index=item["chunk_index"],
                        start_time=item["start_time"],
                        end_time=item["end_time"],
                        content=item["content"],
                    )
                )

            meeting.full_transcript = full_text
            meeting.duration_seconds = duration
            meeting.status = "completed"
            await db.commit()
            logger.info(f"Completed transcription for meeting {meeting_id}.")

        except Exception as exc:
            logger.exception(f"Transcription failed for meeting {meeting_id}: {exc}")
            await db.rollback()
            meeting.status = "failed"
            meeting.error_message = str(exc)
            await db.commit()