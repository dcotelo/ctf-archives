# Back Office image: one image, two services (web :8080, maint :8081).
# Build context is pi-hub/ (see compose.yml). Multi-arch:
#   docker buildx build --platform linux/arm64,linux/amd64 -f backoffice/Dockerfile .
# Base pinned by its multi-arch index digest (python:3.11-slim, 2026-11-24).
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only the code the services run: never event.env (secrets come in as env at run time).
COPY hub/ hub/
COPY backoffice/ backoffice/
RUN python -m compileall -q hub backoffice \
    && useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin hub

USER 10001
EXPOSE 8080 8081
# Overridden per service in compose.yml.
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "10", \
     "--limit-request-field_size", "4096", "--worker-tmp-dir", "/tmp", \
     "backoffice.web:app_from_env()"]
