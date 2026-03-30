"""
Document chunker — splits long documents into overlapping chunks.
Each chunk carries its source metadata so every extracted entity
can be traced back to the original document.
"""

import hashlib
import re


class DocumentChunker:
    """
    Splits text into overlapping sentence-aware chunks.

    Why overlap? Relationships often span sentence boundaries.
    An overlap of 150 chars ensures we don't lose context at chunk edges.

    Usage:
        chunker = DocumentChunker()
        chunks  = chunker.chunk(doc["text"], doc["metadata"])
        # Each chunk: {text, chunk_id, source, chunk_index, total_chunks}
    """

    def __init__(self, chunk_size: int = 800, overlap: int = 150):
        self.chunk_size = chunk_size
        self.overlap    = overlap

    def chunk(self, text: str, metadata: dict) -> list[dict]:
        # Split on sentence boundaries first, then combine into chunks
        sentences = self._split_sentences(text)
        raw_chunks = self._combine_sentences(sentences)

        chunks = []
        for i, chunk_text in enumerate(raw_chunks):
            chunk_text = chunk_text.strip()
            if len(chunk_text) < 30:        # skip tiny fragments
                continue

            chunk_id = hashlib.md5(
                f"{metadata.get('source','')}-{i}-{chunk_text[:50]}".encode()
            ).hexdigest()[:12]

            chunks.append({
                "text":         chunk_text,
                "chunk_id":     chunk_id,
                "chunk_index":  i,
                "source":       metadata.get("source", "unknown"),
                "filepath":     metadata.get("filepath", ""),
            })

        return chunks

    def _split_sentences(self, text: str) -> list[str]:
        # Split on sentence-ending punctuation followed by space+capital
        pattern = r'(?<=[.!?])\s+(?=[A-Z])'
        sentences = re.split(pattern, text)
        return [s.strip() for s in sentences if s.strip()]

    def _combine_sentences(self, sentences: list[str]) -> list[str]:
        chunks  = []
        current = ""

        for sentence in sentences:
            if len(current) + len(sentence) + 1 <= self.chunk_size:
                current = f"{current} {sentence}".strip()
            else:
                if current:
                    chunks.append(current)
                # Start new chunk with overlap from end of previous
                overlap_text = current[-self.overlap:] if len(current) > self.overlap else current
                current = f"{overlap_text} {sentence}".strip()

        if current:
            chunks.append(current)

        return chunks
