from pathlib import Path
from typing import Protocol

from lablens_api.core.config import settings
from lablens_api.core.crypto import decrypt_bytes, encrypt_bytes


class ReportStorage(Protocol):
    def save(self, *, user_id: str, report_id: str, filename: str, content: bytes) -> str:
        pass

    def read(self, storage_key: str) -> bytes:
        pass

    def delete(self, storage_key: str) -> None:
        pass


class StorageConfigurationError(RuntimeError):
    pass


class LocalEncryptedStorage(ReportStorage):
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


class S3EncryptedStorage(ReportStorage):
    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
    ) -> None:
        try:
            import boto3
        except ImportError as exc:
            raise StorageConfigurationError("boto3 is required for S3 storage") from exc

        self.bucket = bucket
        self.client = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
        )

    def save(self, *, user_id: str, report_id: str, filename: str, content: bytes) -> str:
        safe_suffix = Path(filename).suffix.lower() or ".bin"
        key = f"reports/{user_id}/{report_id}{safe_suffix}.encrypted"
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=encrypt_bytes(content),
            ServerSideEncryption="AES256",
        )
        return key

    def read(self, storage_key: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=storage_key)
        encrypted = response["Body"].read()
        return decrypt_bytes(encrypted)

    def delete(self, storage_key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=storage_key)


def create_storage() -> ReportStorage:
    provider = settings.storage_provider.lower()
    if provider == "local":
        return LocalEncryptedStorage()
    if provider == "s3":
        if not settings.s3_bucket:
            raise StorageConfigurationError("LABLENS_S3_BUCKET is required when using S3 storage")
        return S3EncryptedStorage(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
        )
    raise StorageConfigurationError(f"Unsupported storage provider: {settings.storage_provider}")


storage = create_storage()
