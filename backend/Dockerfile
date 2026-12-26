FROM python:3.12-slim

WORKDIR /app

# System deps needed for psycopg, etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Bake the embedding model into the image so cold starts need no download
ENV HF_HOME=/app/.hf
RUN python -c "from vectorstore.embeddings import download_model; download_model()"
ENV HF_HUB_OFFLINE=1

EXPOSE 8000

# Render sets PORT; elsewhere (docker-compose, local runs) it defaults to 8000
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]