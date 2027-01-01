# One image: the API server and the built web UI. Build from the repo root.
FROM node:24-bookworm-slim AS web
WORKDIR /app
COPY . .
RUN npm install -g "$(node -p 'require("./package.json").packageManager')" \
  && pnpm install --frozen-lockfile \
  && pnpm --filter web build

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS server
WORKDIR /app/apps/server
ENV UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=0
COPY apps/server .
COPY packages/studio-server /app/packages/studio-server
RUN uv sync --locked --no-dev

FROM python:3.13-slim-bookworm
# Plugins are fetched with Git, and uv installs the Python packages they ask for.
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY --from=server /usr/local/bin/uv /usr/local/bin/uv
RUN useradd --uid 10001 --create-home app && install -d -o app -g app -m 700 /data
COPY --from=server /app/apps/server /app/apps/server
# The asset pipeline the studio runs (standard library only).
COPY packages/pipeline /app/packages/pipeline
COPY packages/studio-server /app/packages/studio-server
COPY packages/muse /app/packages/muse
COPY packages/apollo /app/packages/apollo
# The engine, so that a container with no network still starts. It is installed as a plugin
# into the volume on the first start, and that one is used when it is there.
COPY scripts/engine.py /app/scripts/engine.py
RUN python /app/scripts/engine.py
# Where the server looks for the UI by default.
COPY --from=web /app/apps/web/out /app/apps/server/src/prometheus/web
ARG APP_VERSION=""
ENV APP_VERSION=$APP_VERSION PATH="/app/apps/server/.venv/bin:$PATH"
# Keep the asset library in the volume.
ENV APOLLO_LIBRARY=/data/library
USER app
VOLUME /data
EXPOSE 8420
HEALTHCHECK CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8420/api/auth/status')"]
CMD ["python", "-m", "prometheus", "serve", "--host", "0.0.0.0", "--port", "8420", "--data-dir", "/data"]
