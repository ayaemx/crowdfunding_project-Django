# Security

Security is the focus of this project. This document describes how the app
protects users and how to report a problem.

## Reporting a vulnerability

Please report security issues privately rather than opening a public issue.
Open a GitHub security advisory on this repository, or contact the maintainer
directly. We aim to acknowledge reports within a few days.

## Controls in place

**Authentication & sessions**
- HttpOnly, SameSite=Lax session cookies; CSRF protection on all unsafe methods.
- No access tokens in `localStorage` (so injected scripts can't read credentials).
- Email activation required; password reset over single-use, time-limited links (24h).
- Login, registration and password-reset responses don't reveal whether an email is registered.

**Authorisation**
- Campaigns are editable only by their owner; there is no delete-by-API.
- "Featured" placement requires a moderator decision.
- Moderation actions are restricted to staff and are recorded.

**Input & uploads**
- Server-side validation of all donation, campaign and account input.
- Uploaded images are verified as real images, re-encoded, and stripped of GPS/EXIF metadata.
- Upload size and field-count limits.

**Abuse limits (rate limiting)**
- Scoped limits on login, registration, password reset, donations, writes, reports and AI calls.

**Transport & headers (production)**
- HTTPS-only cookies, HSTS, SSL redirect.
- `X-Content-Type-Options: nosniff`, referrer policy, `X-Frame-Options: DENY`, COOP.

**Secrets & configuration**
- All secrets and environment specifics come from environment variables; none are committed.
- `DEBUG` is off in production and the app refuses to start without an explicit `DJANGO_SECRET_KEY`.

## Known item from this repo's history

An earlier commit on the public `main` branch contained a hard-coded email
credential (and an old database backup). The current code reads that credential
from an environment variable, but **the value remains in git history**. If you
forked or deployed from an old commit: treat that credential as compromised,
revoke/rotate it, and set a fresh one via environment variables.
