# backend/app/ingestion/chunker.py
import hashlib
import re
from dataclasses import dataclass, field


@dataclass
class Chunk:
    text: str
    metadata: dict = field(default_factory=dict)
    id: str = ""

    def __post_init__(self):
        if not self.id:
            source = self.metadata.get("source_url", "unknown")
            hash_input = f"{source}:{self.text[:100]}"
            self.id = hashlib.sha256(hash_input.encode()).hexdigest()[:16]


def chunk_text(
    text: str,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
    metadata: dict | None = None,
) -> list[Chunk]:
    metadata = metadata or {}
    text = text.strip()
    if not text:
        return []

    sentences = _split_sentences(text)
    chunks: list[Chunk] = []
    current: list[str] = []
    current_text = ""

    for sentence in sentences:
        test_text = " ".join(current + [sentence]) if current else sentence

        if len(test_text) > chunk_size and current:
            # Current chunk is full, save it
            chunks.append(Chunk(text=current_text, metadata=metadata.copy()))

            # Create overlap by taking the last chunk_overlap characters from current_text
            # and using them to seed the next chunk
            if len(current_text) > chunk_overlap:
                overlap_text = current_text[-chunk_overlap:]
                # Find the last complete sentence within the overlap
                last_period = overlap_text.rfind(".")
                if last_period != -1:
                    overlap_text = overlap_text[:last_period + 1]
                current = [overlap_text]
                current_text = overlap_text
            else:
                current = []
                current_text = ""

        current.append(sentence)
        current_text = " ".join(current) if len(current) > 1 else (current[0] if current else "")

    if current and current_text:
        chunks.append(Chunk(text=current_text, metadata=metadata.copy()))

    return chunks


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r'(?<=[.!?])\s+', text)
    return [p.strip() for p in parts if p.strip()]
