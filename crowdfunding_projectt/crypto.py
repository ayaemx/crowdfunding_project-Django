"""Encryption at rest for personal details (phone, birth date, Facebook link).

A copied database or a leaked backup then shows ciphertext, not people. Passwords are
a different case: they are hashed (Argon2id), because nobody ever needs to read them
back. These fields are shown back to their owner, so they are encrypted instead.

Keys: DATA_ENCRYPTION_KEYS, comma separated. The first key encrypts, every key can
decrypt, so a key is rotated by putting a new one in front. The key derived from
DJANGO_SECRET_KEY is always accepted last, which lets the app start without extra
setup and move to a dedicated key later without losing data.
"""

import base64
import hashlib
import logging
from datetime import date
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.db import models

PREFIX = "enc1:"
log = logging.getLogger(__name__)


def _fernet(secret: str) -> Fernet:
    digest = hashlib.sha256(b"ezwa-field-encryption:" + secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


@lru_cache(maxsize=4)
def _box(secrets: tuple) -> MultiFernet:
    return MultiFernet([_fernet(s) for s in secrets])


def _current():
    return _box((*settings.DATA_ENCRYPTION_KEYS, settings.SECRET_KEY))


def encrypt(value: str) -> str:
    return PREFIX + _current().encrypt(value.encode()).decode()


def decrypt(stored: str):
    if not stored.startswith(PREFIX):
        return stored  # written before encryption existed; the data migration rewrites it
    try:
        return _current().decrypt(stored[len(PREFIX) :].encode()).decode()
    except InvalidToken:
        log.error("A personal field could not be decrypted: is a key missing from DATA_ENCRYPTION_KEYS?")
        return None


class EncryptedTextField(models.TextField):
    """Text that is ciphertext in the database and plain text in Python.
    It can't be searched or filtered by value, which is the point."""

    def from_db_value(self, value, expression, connection):
        return None if value in (None, "") else self.to_python(decrypt(value))

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return None if value in (None, "") else encrypt(str(value))


class EncryptedDateField(EncryptedTextField):
    def to_python(self, value):
        return date.fromisoformat(value) if isinstance(value, str) and value else value or None

    def get_prep_value(self, value):
        value = self.to_python(value)
        return None if value is None else encrypt(value.isoformat())

    def formfield(self, **kwargs):
        from django.forms import DateField

        return DateField(required=False, label=self.verbose_name.capitalize())
