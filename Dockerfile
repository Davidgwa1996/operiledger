FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3 AS python-base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 operiledger && mkdir -p /app/backend/staticfiles

FROM python-base AS tools
ENV HYPOTHESIS_STORAGE_DIRECTORY=/tmp/operiledger-hypothesis
COPY backend/requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY backend/ ./
COPY scripts/roles.sql /app/scripts/roles.sql
USER operiledger

FROM tools AS development
COPY --from=frontend /web/dist/ /app/frontend/dist/
ENV DJANGO_SETTINGS_MODULE=config.settings.development
CMD ["sh","-ec","python manage.py migrate --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 2"]

FROM python-base AS production
COPY backend/ ./
COPY --from=frontend /web/dist/ /app/frontend/dist/
COPY scripts/predeploy.py /app/scripts/predeploy.py
ENV DJANGO_SETTINGS_MODULE=config.settings.production
USER operiledger
CMD ["sh","-ec","exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --threads 2 --timeout 30"]
