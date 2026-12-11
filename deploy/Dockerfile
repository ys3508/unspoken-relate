# Unspoken application service, unspoken.api/1 (Phase 8, R43). Synthetic data only.
#
#   docker build -f deploy/Dockerfile -t unspoken-service .
#   docker run --rm -p 8765:8765 unspoken-service                       # ephemeral sessions
#   docker run --rm -p 8765:8765 -v unspoken-data:/data unspoken-service \
#       --mode persistent --data /data                                   # persistent synthetic store
#   docker run --rm --entrypoint /app/deploy/verify-linux.sh unspoken-service   # Linux verification
#
# relate-db 1.6.0 publishes manylinux2014 wheels for x86_64 and aarch64. Linux execution is verified
# by .github/workflows/phase8-linux.yml (both architectures), which builds this image and runs
# verify-linux.sh, including native (on-disk) Relate stores.
# The base image is pinned by digest (the multi-architecture index of python:3.14.0-slim-bookworm,
# resolved from registry-1.docker.io on 2026-12-11), so every build starts from the same bytes.
# Python 3.14.0 matches the development and test interpreter.
FROM python:3.14.0-slim-bookworm@sha256:d13fa0424035d290decef3d575cea23d1b7d5952cdf429df8f5542c71e961576

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --create-home --uid 10001 unspoken
WORKDIR /app

COPY requirements-v2.txt requirements-v2-dev.txt ./
RUN pip install -r requirements-v2.txt -r requirements-v2-dev.txt

COPY pyproject.toml ./
COPY src ./src
COPY schemas ./schemas
COPY fixtures ./fixtures
COPY tests/v2 ./tests/v2
COPY deploy ./deploy
RUN pip install --no-deps . && chmod +x deploy/verify-linux.sh

# The release bundle is generated at build time from the synthetic generators (store files are
# never committed). The engine commit is passed in, since .git is not copied.
ARG ENGINE_COMMIT=unknown
ENV UNSPOKEN_ENGINE_COMMIT=${ENGINE_COMMIT}
RUN python tests/v2/make_phase8_bundle.py /app/bundle && chown -R unspoken /app/bundle
RUN mkdir /data && chown unspoken /data

USER unspoken
# Configuration comes from the environment, so a hosting platform can set it without changing the
# command: PORT (assigned by most platforms), UNSPOKEN_ALLOW_ORIGIN (the frontend origins,
# comma-separated, no wildcard), UNSPOKEN_MODE and UNSPOKEN_DATA (persistent mode on a volume),
# UNSPOKEN_TTL, UNSPOKEN_MAX_SESSIONS. Command-line flags still override them.
ENV UNSPOKEN_BUNDLE=/app/bundle UNSPOKEN_HOST=0.0.0.0 PORT=8765
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD \
    python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8765'),timeout=4).status==200 else 1)"
ENTRYPOINT ["python", "-m", "unspoken.http.server"]
