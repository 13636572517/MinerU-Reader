import json, tempfile
from pathlib import Path
from magazine_reader.library import scan_library

def _write_meta(base: Path, task_id: str, filename: str, status: str, output_dir: str = ""):
    task_dir = base / task_id
    task_dir.mkdir(parents=True)
    (task_dir / "meta.json").write_text(json.dumps({
        "task_id": task_id,
        "filename": filename,
        "status": status,
        "progress": 100 if status == "done" else 50,
        "message": "完成！" if status == "done" else "翻译中...",
        "created_at": "2026-05-27T08:00:00",
        "output_dir": output_dir,
        "error": None,
    }))

def test_scan_returns_empty_for_empty_dir():
    with tempfile.TemporaryDirectory() as tmp:
        assert scan_library(tmp) == []

def test_scan_finds_done_book():
    with tempfile.TemporaryDirectory() as tmp:
        _write_meta(Path(tmp), "abc-123", "test.pdf", "done")
        books = scan_library(tmp)
        assert len(books) == 1
        assert books[0]["task_id"] == "abc-123"
        assert books[0]["status"] == "done"

def test_scan_finds_partial_book():
    with tempfile.TemporaryDirectory() as tmp:
        _write_meta(Path(tmp), "def-456", "other.pdf", "translating")
        books = scan_library(tmp)
        assert len(books) == 1
        assert books[0]["status"] == "translating"

def test_scan_sorted_newest_first():
    with tempfile.TemporaryDirectory() as tmp:
        import time
        _write_meta(Path(tmp), "aaa", "first.pdf", "done")
        time.sleep(0.01)
        _write_meta(Path(tmp), "bbb", "second.pdf", "done")
        books = scan_library(tmp)
        assert books[0]["task_id"] == "bbb"
