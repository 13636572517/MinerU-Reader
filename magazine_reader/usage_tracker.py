import json
import threading
from pathlib import Path
from typing import Any


_DEFAULT_ENTRY = {"requests": 0, "chars": 0, "errors": 0}


class UsageTracker:
    def __init__(self, path: str):
        self._path = Path(path)
        self._lock = threading.Lock()
        self._data: dict[str, Any] = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            try:
                return json.loads(self._path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")

    def record(self, provider: str, chars: int = 0, error: bool = False) -> None:
        with self._lock:
            if provider not in self._data:
                self._data[provider] = dict(_DEFAULT_ENTRY)
            self._data[provider]["requests"] += 1
            self._data[provider]["chars"] += chars
            if error:
                self._data[provider]["errors"] += 1
            self._save()

    def get_stats(self) -> dict[str, dict]:
        with self._lock:
            return (
                {k: dict(v) for k, v in self._data.items()}
                if self._data
                else {"google": dict(_DEFAULT_ENTRY)}
            )
