import json
import threading
from pathlib import Path

_DEFAULTS: dict = {
    "baidu_api_key": "",
    "baidu_secret": "",
    "bailian_api_key": "",
    "bailian_model": "qwen-turbo",
}


class ConfigStore:
    """Persist provider API keys to disk; thread-safe read/write."""

    def __init__(self, path: str):
        self._path = Path(path)
        self._lock = threading.Lock()
        self._data: dict = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            try:
                return {**_DEFAULTS, **json.loads(self._path.read_text(encoding="utf-8"))}
            except Exception:
                pass
        return dict(_DEFAULTS)

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")

    def get(self, key: str, default: str = "") -> str:
        with self._lock:
            return self._data.get(key, default)

    def update(self, **kwargs) -> None:
        with self._lock:
            self._data.update(kwargs)
            self._save()

    def all(self) -> dict:
        with self._lock:
            return dict(self._data)
