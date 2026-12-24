# Ezwa — one image that builds the React frontend and serves it with the Django API.
# Multi-stage so the final image carries only the Python runtime plus the built assets.

# --- Stage 1: build the React frontend -----------------------------------------
FROM node:20-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Stage 2: the Django application -------------------------------------------
FROM python:3.13-slim-bookworm AS app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .
# Bring in the compiled frontend from stage 1 (frontend/dist is git-ignored).
COPY --from=frontend /app/frontend/dist ./frontend/dist

# Compress and hash static files at build time (no database needed here).
RUN DJANGO_DEBUG=0 DJANGO_TESTING=0 \
    DJANGO_SECRET_KEY=build-time-only-not-used-at-runtime \
    DJANGO_ALLOWED_HOSTS=localhost \
    python manage.py collectstatic --noinput

EXPOSE 8000
# Run as an unprivileged user; it only needs to write local uploads.
RUN useradd --create-home app && mkdir -p media && chown -R app:app media
USER app

# start.sh migrates, prepares a fresh database, then starts gunicorn on $PORT.
CMD ["sh", "start.sh"]
