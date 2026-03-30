"""
Document loader — reads .txt and .md files from the raw data directory.
Returns a list of dicts with text + metadata, ready for chunking.
"""

import os
from pathlib import Path


class DocumentLoader:
    """
    Loads all .txt and .md files from a directory.

    Usage:
        loader = DocumentLoader("data/raw/markdown")
        for doc in loader.load_all():
            print(doc["title"], len(doc["text"]))
    """

    def __init__(self, directory: str):
        self.directory = Path(directory)
        if not self.directory.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

    def load_all(self) -> list[dict]:
        docs = []
        for filepath in sorted(self.directory.glob("**/*.txt")) + sorted(self.directory.glob("**/*.md")):
            doc = self._load_file(filepath)
            if doc:
                docs.append(doc)
        print(f"[Loader] Loaded {len(docs)} documents from {self.directory}")
        return docs

    def _load_file(self, filepath: Path) -> dict | None:
        try:
            text = filepath.read_text(encoding="utf-8").strip()
            if not text:
                return None

            # Extract title from first heading or filename
            title = filepath.stem.replace("_", " ")
            for line in text.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break

            return {
                "title": title,
                "text": text,
                "metadata": {
                    "source": filepath.stem,
                    "filepath": str(filepath),
                    "file_type": filepath.suffix,
                }
            }
        except Exception as e:
            print(f"[Loader] Warning — could not read {filepath}: {e}")
            return None
