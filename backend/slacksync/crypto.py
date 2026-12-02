"""Cryptographic utilities: PBKDF2 password hashing, AEAD token encryption, HMAC sessions."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets


PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def _derive_subkeys(master_key: bytes, nonce: bytes) -> tuple[bytes, bytes]:
    enc_key = hmac.new(master_key, b"slacksync-enc-v1" + nonce, hashlib.sha256).digest()
    mac_key = hmac.new(master_key, b"slacksync-mac-v1" + nonce, hashlib.sha256).digest()
    return enc_key, mac_key


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: list[bytes] = []
    counter = 0
    total = 0
    while total < length:
        block = hmac.new(
            enc_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256
        ).digest()
        blocks.append(block)
        total += len(block)
        counter += 1
    return b"".join(blocks)[:length]


def encrypt_secret(plaintext: str, master_key: bytes) -> str:
    """Encrypt sensitive tokens using Encrypt-then-MAC (HMAC-SHA256 CTR + HMAC tag)."""
    if not plaintext:
        return ""
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_subkeys(master_key, nonce)
    raw = plaintext.encode("utf-8")
    stream = _keystream(enc_key, nonce, len(raw))
    ciphertext = bytes(a ^ b for a, b in zip(raw, stream))
    tag = hmac.new(mac_key, b"v1" + nonce + ciphertext, hashlib.sha256).digest()
    return "v1$" + "$".join(
        base64.urlsafe_b64encode(part).decode("ascii") for part in (nonce, ciphertext, tag)
    )


def decrypt_secret(payload: str, master_key: bytes) -> str:
    """Verify integrity MAC and decrypt a secret stored with encrypt_secret."""
    if not payload:
        return ""
    parts = payload.split("$")
    if len(parts) != 4 or parts[0] != "v1":
        raise ValueError("Invalid encrypted secret format.")
    nonce = base64.urlsafe_b64decode(parts[1].encode("ascii"))
    ciphertext = base64.urlsafe_b64decode(parts[2].encode("ascii"))
    tag = base64.urlsafe_b64decode(parts[3].encode("ascii"))
    enc_key, mac_key = _derive_subkeys(master_key, nonce)
    expected_tag = hmac.new(mac_key, b"v1" + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Secret integrity verification failed.")
    stream = _keystream(enc_key, nonce, len(ciphertext))
    plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
    return plaintext.decode("utf-8")


def sign_session_token(session_id: str, master_key: bytes) -> str:
    sig = hmac.new(master_key, session_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{session_id}.{sig}"


def verify_session_token(token: str, master_key: bytes) -> str | None:
    if not token or "." not in token:
        return None
    session_id, sig = token.rsplit(".", 1)
    expected = hmac.new(master_key, session_id.encode("utf-8"), hashlib.sha256).hexdigest()
    if hmac.compare_digest(sig, expected):
        return session_id
    return None
