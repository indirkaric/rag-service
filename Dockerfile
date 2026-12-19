FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --system app
COPY pyproject.toml ./
# Owned by the app user so compose's develop.watch sync can write into /app/app.
COPY --chown=app app ./app
RUN pip install --no-cache-dir .
# Bake the embedding model into the image so the container never downloads at runtime.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='/opt/fastembed')" \
    && chmod -R a+rX /opt/fastembed
ENV RAG_SERVICE_EMBEDDING_CACHE_DIR=/opt/fastembed HF_HUB_OFFLINE=1
COPY alembic.ini ./
COPY alembic ./alembic
USER app
EXPOSE 50005
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 50005"]
