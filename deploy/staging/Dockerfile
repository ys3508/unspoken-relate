# Unspoken Phase 8 reviewer staging: the real application service plus the reviewer gateway in one
# container. Synthetic data only; not an accepted release. Single replica (sessions are in-process).
#
#   docker build -f deploy/staging/Dockerfile --build-arg ENGINE_COMMIT=$(git rev-parse HEAD) -t unspoken-staging .
#   docker run --rm -p 8080:8080 -e PORT=8080 -e ACCESS_KEY=<16+ chars, secret> unspoken-staging
#
# Render (Web Service, Docker runtime): Dockerfile path deploy/staging/Dockerfile, build context the
# repository root, health check path /healthz, secret ACCESS_KEY; leave PORT to Render. See
# docs/v2/phase8/render-staging.md.
#
# - The service (unspoken.api/1) listens on 127.0.0.1:8775 inside the container only.
# - The gateway (frontend/staging/server.mjs) is the only listener on $PORT. It serves the frontend
#   and proxies /api/1/*, /health and /ready, and requires the reviewer key: a one-time
#   /?key=<KEY> link sets an HttpOnly cookie, or HTTP Basic with the key as the password.
#   /api/1/metrics is not exposed. /healthz is open (liveness only).
# - Each session gets its own freshly built synthetic household (ephemeral mode): a new session
#   is a reset.
# Base images are pinned by multi-architecture index digest (resolved from registry-1.docker.io on
# 2026-12-11). The Node runtime comes from the official Node image; no other software is downloaded.
FROM node:22.12.0-bookworm-slim@sha256:35531c52ce27b6575d69755c73e65d4468dba93a25644eed56dc12879cae9213 AS node

FROM python:3.14.0-slim-bookworm@sha256:d13fa0424035d290decef3d575cea23d1b7d5952cdf429df8f5542c71e961576
COPY --from=node /usr/local/bin/node /usr/local/bin/node

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --create-home --uid 10001 unspoken
WORKDIR /app

COPY requirements-v2.txt requirements-v2-dev.txt ./
RUN pip install -r requirements-v2.txt -r requirements-v2-dev.txt && node --version

COPY pyproject.toml ./
COPY src ./src
COPY schemas ./schemas
COPY fixtures ./fixtures
COPY tests/v2 ./tests/v2
COPY deploy ./deploy
COPY frontend ./frontend
RUN pip install --no-deps . && rm -rf frontend/node_modules && chmod +x deploy/staging/run.sh

# The exact commit: --build-arg ENGINE_COMMIT=..., or Render's RENDER_GIT_COMMIT (Render passes its
# environment to Docker builds as build arguments). run.sh also takes it at run time; never guessed.
ARG RENDER_GIT_COMMIT=
ARG ENGINE_COMMIT=${RENDER_GIT_COMMIT}
ENV UNSPOKEN_ENGINE_COMMIT=${ENGINE_COMMIT}
RUN python tests/v2/make_phase8_bundle.py /app/bundle && chown -R unspoken /app/bundle

USER unspoken
ENV UNSPOKEN_BUNDLE=/app/bundle UNSPOKEN_HOST=127.0.0.1 UNSPOKEN_PORT=8775 UNSPOKEN_MODE=ephemeral \
    UNSPOKEN_TTL=900 UNSPOKEN_MAX_SESSIONS=12 PORT=8080
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s CMD \
    node -e "fetch('http://127.0.0.1:'+(process.env.PORT||8080)+'/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
ENTRYPOINT ["/app/deploy/staging/run.sh"]
