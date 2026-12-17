# Single-container deployment: React build + Django API served together (same origin => no CORS, PWA-ready).
# Works on Render (Docker), Fly.io, Railway, any VPS.  Not built in the development sandbox (no Docker there) - see docs/DEPLOYMENT.md.
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 FRONTEND_DIST=/app/frontend_dist
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./
COPY --from=web /web/dist /app/frontend_dist
RUN DJANGO_SECRET_KEY=build-only-not-used-at-runtime python manage.py collectstatic --no-input
RUN useradd -m app && mkdir -p /app/media && chown -R app /app/media
USER app
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --no-input && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2"]
