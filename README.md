# Ezwa (عزوة)

A crowdfunding platform for causes in Egypt — start a campaign, tell its story, and
back the ones you believe in. *Ezwa* means the people who have your back.

**Live:** https://ezwa.onrender.com (free hosting: the first visit can take a minute to wake up)

This started in 2025 as a team training project. This version is a return to it: the same
idea, rebuilt and reviewed the way production systems are, from four angles: backend,
security, network and search. **[docs/ENGINEERING.md](./docs/ENGINEERING.md)** lists what
was wrong, what changed, and the measurements before and after.

---

## Highlights

- **Campaigns** with photos, categories, tags, updates and a backers list (with an anonymous option).
- **Donations** with server-side validation (campaign running, sensible limits, not your own campaign).
- **Accounts** with email activation and password reset; sign-in by secure session cookie.
- **AI campaign coach** for creators and an **AI cause finder** for donors (Cloudflare Workers AI, with a rule-based fallback so the feature still works offline).
- **Moderation** tools: featured-campaign approvals, reported campaigns and comments, hide/restore — every action recorded.

## Tech

- **Backend:** Django 5 + Django REST Framework, Postgres (SQLite locally).
- **Frontend:** React + Vite, React Router, TanStack Query.
- **Serving:** the React build is served by Django on one origin, so auth cookies stay first-party and there's no CORS surface.
- **Storage:** S3-compatible object storage (Cloudflare R2) for uploads in production.

## Security posture

Security was the point of the rebuild. See [SECURITY.md](./SECURITY.md) for the full list. In short:

- HttpOnly session cookies + CSRF — no access tokens in `localStorage`.
- Owner-only edits; no delete-by-API; "featured" requires a moderator.
- Uploaded images are verified, re-encoded and stripped of GPS/EXIF data.
- Rate limits on login, registration, password reset, donations, reports and AI calls.
- Auth responses don't reveal which emails are registered.
- All secrets and environment specifics come from environment variables.
- Security headers (HSTS, nosniff, referrer policy, frame-deny) and HTTPS-only cookies in production.
- Passwords hashed with Argon2id; phone, birth date and Facebook link encrypted in the database.
- Limits per real client address (forged proxy headers are ignored) and per account.
- Security events as JSON, with ready-made Wazuh rules in [ops/wazuh](./ops/wazuh).
- 104 automated backend tests, run on Postgres in CI, plus dependency, code and secret scans.

---

## Run it locally

**Requirements:** Python 3.13, Node 20.

```bash
# Backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # defaults are fine for local work
python manage.py migrate
python manage.py createsuperuser   # optional: an admin / first moderator
python manage.py runserver         # API at http://localhost:8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev                        # app at http://localhost:5173 (proxies /api to :8000)
```

Without SMTP settings, activation and reset emails print to the backend terminal — just copy the link from there.

## Tests and checks

```bash
DJANGO_TESTING=1 DJANGO_SECRET_KEY=dev python manage.py test   # backend
cd frontend && npm run lint && npm run build                   # frontend
```

CI runs all of the above on every push (see `.github/workflows/ci.yml`).

---

## Deploy

The app ships as a single Docker image (multi-stage: build the React app, then serve it with Django). It runs on any container host — Render, Railway, Fly.io.

### Render (recommended, has a free tier)

1. Push this repo to GitHub.
2. Create a **Cloudflare R2** bucket for photos; note the endpoint URL, an access key/secret, and a public bucket URL.
3. In Render: **New → Blueprint**, point it at this repo (it reads `render.yaml`, creating the web service and a Postgres database).
4. Fill the values Render asks for:
   - Administrator: `ADMIN_EMAIL`, `ADMIN_PASSWORD` (created on the first start; delete the password variable after signing in)
   - Email: `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`. The blueprint uses Brevo on port 2525, because free instances block the usual SMTP ports. Without these, emails print to the service log.
   - Storage: `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_PUBLIC_DOMAIN`. Without these, uploaded photos are lost on restart.
   - Optional AI: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_TOKEN`
   - The secret key, database URL and hostname are set automatically. For a custom domain, also set `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` and `SITE_URL`.
5. Deploy. `start.sh` applies migrations and creates the default categories on start.

> `DEMO_DATA=1` fills the site with fictional campaigns, clearly labelled as a demo; set it to `0` and redeploy to remove them.

> The free setup runs one process, so limits are counted in memory. Set `REDIS_URL` before running more than one worker.

> For Google Search Console, set `GOOGLE_SITE_VERIFICATION`, then submit `/sitemap.xml` there.

> Render's free Postgres expires 30 days after creation and the free web service sleeps when idle: fine for a demo, upgrade for anything long-lived.

All configuration is environment variables (see `.env.example`), so the same image runs anywhere.
