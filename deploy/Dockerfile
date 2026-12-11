# Unspoken application service, unspoken.api/1 (Phase 8, R43). Synthetic data only.
#
#   docker build -f deploy/Dockerfile -t unspoken-service .
#   docker run --rm -p 8765:8765 unspoken-service                       # ephemeral sessions
#   docker run --rm -p 8765:8765 -v unspoken-data:/data unspoken-service \
#       --mode persistent --data /data                                   # persistent synthetic store
#   docker run --rm --entrypoint /app/deploy/verify-linux.sh unspoken-service   # Linux verification
#
# relate-db 1.6.0 publishes manylinux2014 wheels for x86_64 and aarch64. Running it on Linux has
# NOT been verified yet (no container runtime on the build machine): that is what
# verify-linux.sh is for.
# The base image is pinned by tag, not digest: pin the digest once the image has been pulled
# and verified on the target host.
FROM python:3.12-slim-bookworm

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
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD \
    python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8765/health',timeout=4).status==200 else 1)"
ENTRYPOINT ["python", "-m", "unspoken.http.server", "--bundle", "/app/bundle", "--host", "0.0.0.0", "--port", "8765"]
