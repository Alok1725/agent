# One image for both the one-off setup job and the web server.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Libraries first: this layer is reused as long as requirements.txt does not change.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Run as an ordinary user, not root.
RUN useradd --create-home --uid 10001 helpdesk
USER helpdesk

# Download the embedding model into the image, so containers start without the internet.
RUN python -c "from fastembed import TextEmbedding; from pathlib import Path; \
TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir=str(Path.home() / '.cache' / 'fastembed'))"

COPY --chown=helpdesk app ./app
COPY --chown=helpdesk data ./data

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.api.main:real_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
