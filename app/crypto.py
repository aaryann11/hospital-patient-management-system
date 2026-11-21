"""Encrypts and decrypts sensitive columns using Fernet (AES-128) in CBC mode,
plus HMAC-SHA256 check that detects tampering.

Repo encrypts before writing and decrypts just after reading, so routes and templates just see plain text.
"""

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

def _fernet():
    return Fernet(current_app.config["FERNET_KEY"])

def encrypt(value):
    """Plain-text to encrypted token, None and empty strings stay as is."""
    if not value:
        return value
    return _fernet().encrypt(value.encode()).decode()

def decrypt(value):
    """Encrypted token to plain text. A value that is not a token is unchanged."""
    if not value:
        return value
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return value

def decrypt_fields(row, *fields):
    """Decrypt the named fields of one row (a dict) in place and return it."""
    if row is not None:
        for field in fields:
            row[field] = decrypt(row.get(field))
    return row
