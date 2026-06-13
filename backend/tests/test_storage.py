from pathlib import Path

import pytest

from lablens_api.core.config import settings
from lablens_api.services.storage import (
    LocalEncryptedStorage,
    StorageConfigurationError,
    create_storage,
)


def test_local_storage_encrypts_and_decrypts_content(tmp_path: Path) -> None:
    storage = LocalEncryptedStorage(base_dir=tmp_path)

    key = storage.save(
        user_id="user-1",
        report_id="report-1",
        filename="report.pdf",
        content=b"plain report bytes",
    )

    encrypted_on_disk = (tmp_path / key).read_bytes()
    assert encrypted_on_disk != b"plain report bytes"
    assert storage.read(key) == b"plain report bytes"

    storage.delete(key)
    assert not (tmp_path / key).exists()


def test_local_storage_rejects_path_traversal(tmp_path: Path) -> None:
    storage = LocalEncryptedStorage(base_dir=tmp_path)

    with pytest.raises(ValueError, match="Invalid storage key"):
        storage.read("../outside")


def test_create_storage_rejects_missing_s3_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "storage_provider", "s3")
    monkeypatch.setattr(settings, "s3_bucket", None)

    with pytest.raises(StorageConfigurationError, match="LABLENS_S3_BUCKET"):
        create_storage()
