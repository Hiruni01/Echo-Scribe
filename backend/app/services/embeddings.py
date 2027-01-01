import logging
from typing import List
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

# Matches Vector(384) in backend/app/models/meeting.py
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
_embedding_model: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        logger.info(f"Loading embedding model '{EMBEDDING_MODEL_NAME}' on CPU...")
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME, device="cpu")
    return _embedding_model


def generate_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """Generates normalized 384-d embeddings for a list of transcript chunks."""
    if not texts:
        return []
    model = get_embedding_model()
    vectors = model.encode(texts, normalize_embeddings=True)
    return vectors.tolist()


def generate_query_embedding(query: str) -> List[float]:
    """Generates a single normalized 384-d embedding for a search query."""
    model = get_embedding_model()
    vector = model.encode(query, normalize_embeddings=True)
    return vector.tolist()