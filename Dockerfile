# One image for both Cloud Run workloads:
#   service (default CMD): uvicorn serving the FastAPI app and the built React app
#   job: python -m crypto_desk.desk --once   (one trading round, triggered by Cloud Scheduler)

# ---- Build the React frontend ----
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Runtime ----
FROM python:3.12-slim

# Node.js runs the researcher's npm-based MCP servers (memory graph and Tavily search).
# Install them globally now so each trading round doesn't download them again.
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && npm install -g mcp-memory-libsql tavily-mcp \
 && npm cache clean --force

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH"

COPY crypto_desk ./crypto_desk
COPY --from=web /web/dist ./frontend/dist

# Cloud Run supplies PORT. Firestore holds state, since containers are ephemeral.
ENV PORT=8080 STORAGE=firestore
RUN useradd --create-home app && mkdir -p /app/memory && chown app /app/memory
USER app

CMD exec uvicorn crypto_desk.api:app --host 0.0.0.0 --port "${PORT}" --workers 2 --proxy-headers --forwarded-allow-ips "*" --timeout-keep-alive 65
