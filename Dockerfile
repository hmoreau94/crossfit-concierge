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
RUN pip install --no-cache-dir .
ENV CONCIERGE_DATA=/data
EXPOSE 8099
CMD ["uvicorn", "concierge.main:app_factory", "--factory", "--host", "0.0.0.0", "--port", "8099"]
