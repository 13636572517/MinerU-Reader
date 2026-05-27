import json
from pathlib import Path


def test_checkpoint_file_written(tmp_path):
    from magazine_reader.api import _save_checkpoint
    _save_checkpoint(str(tmp_path), 3, ["p1", "p2", "p3"])
    data = json.loads((tmp_path / "translation_checkpoint.json").read_text())
    assert data["total_pages"] == 3
    assert data["zh_pages"] == ["p1", "p2", "p3"]


def test_load_checkpoint_returns_none_when_missing(tmp_path):
    from magazine_reader.api import _load_checkpoint
    assert _load_checkpoint(str(tmp_path)) is None


def test_load_checkpoint_returns_data(tmp_path):
    from magazine_reader.api import _save_checkpoint, _load_checkpoint
    _save_checkpoint(str(tmp_path), 5, ["a", "b"])
    data = _load_checkpoint(str(tmp_path))
    assert data["zh_pages"] == ["a", "b"]
    assert data["total_pages"] == 5
