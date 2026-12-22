# Stage 1: build the PWA (Svelte + Vite) into /build/web
FROM node:22-slim AS web
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

# Stage 2: the API, serving the built PWA from ./web
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY concierge ./concierge
COPY --from=web /build/web ./web
RUN pip install --no-cache-dir . \
 && useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin app
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
ENV CONCIERGE_DATA=/data
EXPOSE 8099
# Calendar feed URLs carry their secret token in the path, so requests are not access-logged.
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8099/api/health', timeout=4)" || exit 1
# The entrypoint fixes /data ownership, then drops root (setpriv) before starting the app.
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "concierge.main:app_factory", "--factory", "--host", "0.0.0.0", "--port", "8099", "--no-access-log"]
