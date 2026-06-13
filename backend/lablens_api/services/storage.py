from pathlib import Path

from lablens_api.core.config import settings
from lablens_api.core.crypto import decrypt_bytes, encrypt_bytes


class LocalEncryptedStorage:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or settings.storage_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, *, user_id: str, report_id: str, filename: str, content: bytes) -> str:
        safe_suffix = Path(filename).suffix.lower() or ".bin"
        user_dir = self.base_dir / user_id
        user_dir.mkdir(parents=True, exist_ok=True)
        path = user_dir / f"{report_id}{safe_suffix}.encrypted"
        path.write_bytes(encrypt_bytes(content))
        return str(path.relative_to(self.base_dir))

    def read(self, storage_key: str) -> bytes:
        path = self._resolve_key(storage_key)
        return decrypt_bytes(path.read_bytes())

    def delete(self, storage_key: str) -> None:
        path = self._resolve_key(storage_key)
        if path.exists():
            path.unlink()

    def _resolve_key(self, storage_key: str) -> Path:
        path = (self.base_dir / storage_key).resolve()
        base = self.base_dir.resolve()
        if base not in path.parents and path != base:
            raise ValueError("Invalid storage key")
        return path


storage = LocalEncryptedStorage()

