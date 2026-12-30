"""Password, opaque-token, CSRF, and sensitive-payload primitives."""

import base64
import hashlib
import hmac
import json
import re
import secrets
import unicodedata
from datetime import UTC, datetime
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from email_validator import EmailNotValidError, validate_email

from scale_model_collection.config import Settings

COMMON_PASSWORDS = {
    "123456789012345",
    "correcthorsebatterystaple",
    "passwordpassword",
    "qwertyqwertyqwerty",
    "password123456789",
    "qwerty123456789",
    "123456789qwerty",
    "qwertyuiopasdfghjkl",
    "qwertyuiopasdfghjklzxcvbnm",
    "abcdefghijklmnopqrstuvwxyz",
    "йцукенгшщзхъфывапролджэячсмитьбю",
    "пароль123456789",
    "omaverstaspassword",
}


def _common_password(folded: str) -> bool:
    # Normalize only the denylist comparison. Actual passwords retain spaces
    # and Unicode, and existing hashes continue to verify with NFC.
    comparable = unicodedata.normalize("NFKC", folded)
    compact = "".join(c for c in comparable if c.isalnum())
    if any(comparable[:size] * (len(comparable) // size) == comparable for size in range(1, 7)):
        return True
    if len(compact) < 8:
        return False
    if compact in COMMON_PASSWORDS:
        return True
    if re.fullmatch(r"(?:password|пароль|qwerty|йцукен|omaverstas|letmein)\d*", compact):
        return True
    return compact in "1234567890" * 14 or compact in "0987654321" * 14


class PasswordPolicyError(ValueError):
    """Raised with a stable error code for a rejected password."""


def utcnow() -> datetime:
    return datetime.now(UTC)


def normalize_email(raw: str) -> str:
    try:
        normalized = validate_email(raw.strip(), check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ValueError("AUTH_EMAIL_INVALID") from exc
    return normalized.casefold()


def normalize_password(raw: str, *, email: str | None = None) -> str:
    password = unicodedata.normalize("NFC", raw)
    length = len(password)
    if length < 15 or length > 128:
        raise PasswordPolicyError("AUTH_PASSWORD_LENGTH")
    folded = password.casefold()
    email_local = email.split("@", 1)[0].casefold() if email and "@" in email else None
    if _common_password(folded) or (
        email_local and len(email_local) >= 4 and email_local in folded
    ):
        raise PasswordPolicyError("AUTH_PASSWORD_BLOCKED")
    return password


def password_hasher(settings: Settings) -> PasswordHasher:
    return PasswordHasher(
        time_cost=settings.argon2_time_cost,
        memory_cost=settings.argon2_memory_kib,
        parallelism=settings.argon2_parallelism,
        hash_len=32,
        salt_len=16,
    )


def hash_password(password: str, settings: Settings) -> str:
    return password_hasher(settings).hash(password)


def verify_password(password: str, encoded: str, settings: Settings) -> tuple[bool, str | None]:
    hasher = password_hasher(settings)
    normalized = unicodedata.normalize("NFC", password)
    try:
        hasher.verify(encoded, normalized)
    except InvalidHashError, VerificationError, VerifyMismatchError:
        return False, None
    replacement = hasher.hash(normalized) if hasher.check_needs_rehash(encoded) else None
    return True, replacement


def generate_token() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")


def token_digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def constant_time_digest_matches(token: str, expected: bytes) -> bool:
    return hmac.compare_digest(token_digest(token), expected)


def _decode_aes_key(settings: Settings) -> bytes:
    try:
        key = base64.urlsafe_b64decode(settings.email_payload_key.get_secret_value())
    except ValueError as exc:
        raise ValueError("SMC_EMAIL_PAYLOAD_KEY must be base64url") from exc
    if len(key) != 32:
        raise ValueError("SMC_EMAIL_PAYLOAD_KEY must decode to exactly 32 bytes")
    return key


def encrypt_job_payload(payload: dict[str, Any], *, job_id: str, settings: Settings) -> bytes:
    nonce = secrets.token_bytes(12)
    plaintext = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ciphertext = AESGCM(_decode_aes_key(settings)).encrypt(nonce, plaintext, job_id.encode("ascii"))
    return b"\x01" + nonce + ciphertext


def decrypt_job_payload(payload: bytes, *, job_id: str, settings: Settings) -> dict[str, Any]:
    if len(payload) < 30 or payload[0] != 1:
        raise ValueError("unsupported encrypted job payload")
    keys = [_decode_aes_key(settings)]
    if settings.email_payload_previous_key is not None:
        keys.append(
            base64.urlsafe_b64decode(settings.email_payload_previous_key.get_secret_value())
        )
    for key in keys:
        try:
            plaintext = AESGCM(key).decrypt(payload[1:13], payload[13:], job_id.encode("ascii"))
            break
        except InvalidTag:
            continue
    else:
        raise InvalidTag
    decoded = json.loads(plaintext)
    if not isinstance(decoded, dict):
        raise ValueError("invalid encrypted job payload")
    return decoded


def create_anonymous_csrf(settings: Settings, *, now: datetime | None = None) -> str:
    issued = int((now or utcnow()).timestamp())
    nonce = generate_token()
    body = f"{issued}.{nonce}"
    signature = hmac.new(
        settings.csrf_signing_secret.get_secret_value().encode(),
        body.encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{body}.{signature}"


def validate_anonymous_csrf(token: str, settings: Settings, *, now: datetime | None = None) -> bool:
    try:
        issued_text, nonce, signature = token.split(".", 2)
        issued = int(issued_text)
    except ValueError, AttributeError:
        return False
    body = f"{issued}.{nonce}"
    expected = hmac.new(
        settings.csrf_signing_secret.get_secret_value().encode(),
        body.encode(),
        hashlib.sha256,
    ).hexdigest()
    age = int((now or utcnow()).timestamp()) - issued
    return 0 <= age <= 3600 and hmac.compare_digest(signature, expected)
