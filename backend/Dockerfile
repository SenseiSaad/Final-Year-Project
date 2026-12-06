# DocuTrust AI API (Django + gunicorn). Build context is this folder:
#   docker build -t docutrust-api backend
# The same image runs locally (docker compose) and on AWS ECS Fargate (linux/arm64 there).
FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# OCR for scanned PDFs and images (English and Urdu), and curl for the health check
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-urd poppler-utils curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY manage.py config.toml texts.toml ./
COPY core core
COPY accounts accounts
COPY site_pages site_pages
COPY workspace workspace
COPY docutrust_site docutrust_site
COPY prompts prompts
COPY templates templates
COPY docker/gunicorn.conf.py docker/entrypoint.sh ./docker/

# Static files for the Django admin. The key below is only used for this build step.
RUN DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput \
    && chmod +x docker/entrypoint.sh \
    && useradd --system --uid 10001 --home-dir /app app \
    && mkdir -p /app/media /app/data \
    && chown -R app:app /app/media /app/data

USER app
ENV DJANGO_DEBUG=0 \
    PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/api/workspace/health/" || exit 1

ENTRYPOINT ["docker/entrypoint.sh"]
CMD ["gunicorn", "docutrust_site.wsgi:application", "-c", "docker/gunicorn.conf.py"]
