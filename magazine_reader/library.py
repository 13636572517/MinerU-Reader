import json
from pathlib import Path
from typing import Any


def scan_library(work_dir: str) -> list[dict[str, Any]]:
    """Return all books found in work_dir, newest first, based on meta.json files."""
    books = []
    for meta_file in Path(work_dir).glob("*/meta.json"):
        try:
            data = json.loads(meta_file.read_text(encoding="utf-8"))
            books.append(data)
        except Exception:
            continue
    books.sort(key=lambda b: b.get("created_at", ""), reverse=True)
    return books
