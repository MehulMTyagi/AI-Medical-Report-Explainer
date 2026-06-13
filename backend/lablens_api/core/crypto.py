import base64
import hashlib

from cryptography.fernet import Fernet

from lablens_api.core.config import settings


def _derive_development_key() -> bytes:
    digest = hashlib.sha256(settings.secret_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet() -> Fernet:
    key = settings.encryption_key.encode("utf-8") if settings.encryption_key else _derive_development_key()
    return Fernet(key)


def encrypt_text(value: str) -> str:
    return get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_text(value: str) -> str:
    return get_fernet().decrypt(value.encode("utf-8")).decode("utf-8")


def encrypt_bytes(value: bytes) -> bytes:
    return get_fernet().encrypt(value)


def decrypt_bytes(value: bytes) -> bytes:
    return get_fernet().decrypt(value)

