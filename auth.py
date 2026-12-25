"""Lightweight password verification and signed demo-session helpers."""

import hashlib
import hmac
import os
import secrets

from dotenv import load_dotenv
from itsdangerous import BadSignature, URLSafeTimedSerializer

load_dotenv()

SESSION_COOKIE = "clinic_session"
SESSION_MAX_AGE = 8 * 60 * 60
PASSWORD_ITERATIONS = 260_000
SESSION_SECRET_KEY = os.getenv("SESSION_SECRET_KEY", "").strip()
if (
    not SESSION_SECRET_KEY
    or SESSION_SECRET_KEY == "replace-with-a-random-secret-before-deployment"
):
    SESSION_SECRET_KEY = secrets.token_urlsafe(32)
_serializer = URLSafeTimedSerializer(SESSION_SECRET_KEY, salt="clinic-session-v1")


def hash_password(password):
    """Return a new salted hash in the format that verify_password reads."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, encoded_hash):
    """Verify a password stored as pbkdf2_sha256$iterations$salt_hex$digest_hex."""
    try:
        algorithm, iterations, salt_hex, expected_hex = encoded_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iteration_count = int(iterations)
        if not 1 <= iteration_count <= 1_000_000:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
    except (AttributeError, TypeError, ValueError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iteration_count
    )
    return hmac.compare_digest(actual, expected)


def create_session_token(user):
    return _serializer.dumps(
        {
            "user_id": user["user_id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
        }
    )


def read_session_token(token):
    try:
        user = _serializer.loads(token, max_age=SESSION_MAX_AGE)
    except BadSignature:
        return None
    if (
        not isinstance(user, dict)
        or not isinstance(user.get("user_id"), int)
        or user.get("role") not in {"ADMIN", "DOCTOR", "STAFF", "PATIENT"}
        or not all(isinstance(user.get(key), str) for key in ("username", "full_name"))
    ):
        return None
    return user
