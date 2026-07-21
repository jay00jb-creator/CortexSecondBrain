FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

# OCR (tesseract) and audio decoding (ffmpeg) for the ingestion extractors
RUN apt-get update && \
    apt-get install -y --no-install-recommends tesseract-ocr ffmpeg && \
    rm -rf /var/lib/apt/lists/*

# Layer-cache dependencies: install from pyproject before copying source
COPY pyproject.toml ./
RUN pip install --upgrade pip && \
    python - <<'EOF'
import tomllib, subprocess
with open("pyproject.toml", "rb") as f:
    data = tomllib.load(f)
deps = data["project"]["dependencies"] + data["project"]["optional-dependencies"]["dev"]
subprocess.check_call(["pip", "install", *deps])
EOF

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY tests ./tests
RUN pip install --no-deps -e .

RUN useradd -m appuser && chown -R appuser /srv
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
