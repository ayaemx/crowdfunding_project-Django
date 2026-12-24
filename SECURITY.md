# Security

How the app protects the people who use it, and how to report a problem.

## Reporting a vulnerability

Please report security issues privately rather than opening a public issue.
Open a GitHub security advisory on this repository, or contact the maintainer
directly. We aim to acknowledge reports within a few days.

The same contact is published at `/.well-known/security.txt`.

## Controls in place

**Accounts and sessions**
- Passwords hashed with Argon2id (OWASP baseline); older hashes upgrade at the next sign-in.
- HttpOnly, SameSite=Lax session cookies and CSRF protection. No tokens in `localStorage`.
- Email activation, and password reset through single-use links that expire in 24 hours.
- Sign-up, sign-in and reset answer the same way, in about the same time, whether or not an account exists.
- Limits per client network, plus a 15-minute pause for an account after 10 failed sign-ins.

**Personal data**
- Phone, birth date and Facebook link are encrypted in the database, with key rotation.
- Logs never hold email addresses, query strings, request bodies or cookies. Accounts appear as a keyed hash.
- Photos are re-encoded, which removes GPS and other metadata.
- People can delete their own account.

**Authorisation**
- Campaigns are editable only by their owner, and never deleted through the API.
- Moderation is for staff only, and reports record who reviewed them.

**Input**
- All input is validated on the server; all database access goes through the ORM with bound parameters.
- Database constraints refuse impossible rows even if a check in the code is missed.
- Uploads can only reach the JPEG, PNG and WebP decoders, with size and pixel limits.

**Network and browser**
- The client address comes only from the header the platform's edge overwrites; `X-Forwarded-For` is ignored.
- HTTPS only, HSTS, a strict Content-Security-Policy with no inline scripts, `nosniff`, no framing, COOP and CORP.

**Operations**
- Every request has an id. Security events are JSON lines; Wazuh rules are in `ops/wazuh`.
- CI scans dependencies, code patterns and the full git history for secrets (`.gitleaks.toml` adds rules of our own).
- All secrets come from environment variables. The app refuses to start in production without its key.

## Known limits

- Email addresses are stored readable, because sign-in and messages need them.
- With the default single process, limits are held in memory and reset when the server restarts.
- The Wazuh rules are checked for valid XML and matching event names in CI, not against a running manager.
