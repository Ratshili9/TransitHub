# TransitHub v0.2 — single-container image: builds the PWA and serves it with the FastAPI API.
# Local:   docker build -t transithub . && docker run -p 8000:8000 -v transithub-data:/data \
#            -e TH_ADMIN_CODE=<long-random-code> transithub
# Hosts:   Render / Railway / Fly.io / any Docker host. Persist /data for the SQLite DB.
# (Set TH_DB_PATH to a mounted volume path; default here is /data/transithub.db.)

FROM node:24-alpine AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TH_DB_PATH=/data/transithub.db
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ ./backend/
COPY --from=web /app/frontend/dist ./frontend/dist
RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000
# FastAPI serves the PWA + /api on one origin. For the January pilot one worker is
# right (in-process simulation ticker); scale later with Postgres + multiple workers.
CMD ["sh", "-c", "cd backend && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
