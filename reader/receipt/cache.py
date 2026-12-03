"""On-disk cache of read results, keyed by image hash, mode and model."""
import hashlib
from pathlib import Path
from typing import Optional

from .models import ReadResult


class ResultCache:
    def __init__(self, directory: Path):
        self.directory = directory

    @staticmethod
    def image_hash(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def _path(self, image_hash: str, mode: str, model: str) -> Path:
        return self.directory / f"{image_hash}_{mode}_{model.replace(':', '_')}.json"

    def get(self, image_hash: str, mode: str, model: str) -> Optional[ReadResult]:
        path = self._path(image_hash, mode, model)
        return ReadResult.model_validate_json(path.read_text(encoding="utf-8")) if path.exists() else None

    def put(self, image_hash: str, mode: str, model: str, result: ReadResult) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        self._path(image_hash, mode, model).write_text(result.model_dump_json(), encoding="utf-8")
