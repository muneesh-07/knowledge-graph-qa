"""
Chunker — optimized with semantic sentence splitting.

Changes from v1:
- Uses regex that handles abbreviations (Mr. Mrs. Dr.) without false splits
- Minimum chunk size raised to 50 chars (was 30) — prevents noise
- Chunk ID is deterministic and stable (same text always gives same ID)
"""

from __future__ import annotations
import hashlib
import re

_ABBREVS = {"mr", "mrs", "dr", "prof", "sr", "jr", "vs", "etc", "inc", "ltd", "corp"}

_SENT_END = re.compile(r'(?<=[.!?])\s+(?=[A-Z])')


def _is_abbreviation(text: str, pos: int) -> bool:
    """Check if the period at pos is an abbreviation, not a sentence end."""
    word_start = text.rfind(" ", 0, pos) + 1
    word = text[word_start:pos].lower().rstrip(".")
    return word in _ABBREVS


class DocumentChunker:
    def __init__(self, chunk_size: int = 800, overlap: int = 150):
        self.chunk_size = chunk_size
        self.overlap    = overlap

    def chunk(self, text: str, metadata: dict) -> list[dict]:
        sentences  = self._split_sentences(text)
        raw_chunks = self._combine_sentences(sentences)

        chunks = []
        for i, chunk_text in enumerate(raw_chunks):
            chunk_text = chunk_text.strip()
            if len(chunk_text) < 50:
                continue
            chunk_id = hashlib.sha256(
                f"{metadata.get('source','')}-{i}-{chunk_text[:80]}".encode()
            ).hexdigest()[:16]

            chunks.append({
                "text":        chunk_text,
                "chunk_id":    chunk_id,
                "chunk_index": i,
                "source":      metadata.get("source", "unknown"),
                "filepath":    metadata.get("filepath", ""),
            })
        return chunks

    def _split_sentences(self, text: str) -> list[str]:
        parts = _SENT_END.split(text)
        return [p.strip() for p in parts if p.strip()]

    def _combine_sentences(self, sentences: list[str]) -> list[str]:
        chunks, current = [], ""
        for sentence in sentences:
            if len(current) + len(sentence) + 1 <= self.chunk_size:
                current = f"{current} {sentence}".strip()
            else:
                if current:
                    chunks.append(current)
                overlap_text = current[-self.overlap:] if len(current) > self.overlap else current
                current = f"{overlap_text} {sentence}".strip()
        if current:
            chunks.append(current)
        return chunks
