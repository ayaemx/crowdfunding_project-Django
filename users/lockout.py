"""Slow down password guessing against ONE account from MANY addresses.

The per-IP limit stops one machine; a botnet uses each address once. This counts failed
sign-ins per account, whether or not the account exists (so it reveals nothing).
After LIMIT failures the account pauses for WINDOW seconds. A password reset by email
clears it, so the real owner is never stuck behind an attacker.
"""

from django.core.cache import cache

from crowdfunding_projectt.observability import pseudonym

LIMIT = 10
WINDOW = 15 * 60


def _key(email):
    return f"login-failures:{pseudonym(email)}"


def is_locked(email) -> bool:
    return cache.get(_key(email), 0) >= LIMIT


def record_failure(email) -> int:
    key = _key(email)
    cache.add(key, 0, WINDOW)
    try:
        return cache.incr(key)
    except ValueError:  # expired between the two calls
        cache.set(key, 1, WINDOW)
        return 1


def clear(email):
    cache.delete(_key(email))
