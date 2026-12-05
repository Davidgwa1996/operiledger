FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3 AS python
COPY backend/requirements.txt /requirements.txt
RUN python -m pip install --no-cache-dir -r /requirements.txt

FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f AS web
WORKDIR /work/frontend
COPY frontend/package*.json ./
RUN npm ci --no-fund
COPY frontend/ ./
RUN npm run build

FROM mcr.microsoft.com/playwright:v1.65.2-noble@sha256:d25b33f3d4d72b7cdc149823ebe8ced8df5d9cd2ceb543cfc92e1bfac071d2e5
COPY --from=python /usr/local/ /opt/python/
COPY --from=web /usr/local/ /opt/node/
ENV PATH="/opt/node/bin:/opt/python/bin:${PATH}" LD_LIBRARY_PATH="/opt/python/lib" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /work/frontend
COPY --from=web --chown=pwuser:pwuser /work/frontend/ ./
COPY backend/ /work/backend/
RUN mkdir -p /work/backend/staticfiles
COPY scripts/e2e_server.py /work/scripts/e2e_server.py
USER pwuser
CMD ["npm", "run", "test:e2e"]
