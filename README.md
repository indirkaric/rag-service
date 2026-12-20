# rag-service

FastAPI service, port 50005, API under `/rag-service` (docs: `/rag-service/docs`). A RAG knowledge
base on Postgres + pgvector: collections of documents, Markdown-aware chunking, local embeddings
(`fastembed`, `BAAI/bge-small-en-v1.5`, 384 dims) and hybrid search (vector + full-text, fused with
Reciprocal Rank Fusion).

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 50005
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest --cov=app
```

The database is `RAG_SERVICE_DATABASE_URL` (default `postgresql+psycopg://rag_app:rag_app@localhost:5472/rag`,
the `rag-db` container below). Tests in `tests/repositories/` run against a real Postgres only when
`RAG_SERVICE_TEST_DATABASE_URL` is set; otherwise they skip. The Docker image bakes the model in and
runs `alembic upgrade head` before uvicorn.

## Running with Docker

rag-service is standalone factory tooling, **not** part of the `development` stack: `docker-compose.yml`
gives it its own database (`rag-db`, `pgvector/pgvector:pg16`), volume and network.

```bash
cp .env.example .env                        # optional: RAG_DB_PORT, RAG_DB_USER, RAG_DB_PASSWORD, RAG_DB_NAME
docker compose --profile dev up -d --build  # start rag-db and rag-service
curl localhost:50005/rag-service/health     # {"status":"UP"}
docker compose --profile dev down           # stop; the data is kept
```

- **Hot reload:** `docker compose --profile dev-hot-reload up --build --watch`. Edits under `app/`
  are synced into the container and restart the service.
- **Data:** the knowledge base lives in the volume `rag-service_rag-db-data`.
- **Reset:** `docker compose --profile dev down -v` deletes the volume. The next `up` re-creates the
  schema and the `vector` extension through `alembic upgrade head`.
- **Ports:** 5472 for `rag-db` (`RAG_DB_PORT`) and 50005 for the service.
- **Host run against `rag-db`:** `docker compose --profile dev up -d rag-db`, then the venv/alembic/uvicorn
  commands above.
- **Real-Postgres tests:** use a separate `rag_test` database in `rag-db`:

  ```bash
  docker exec rag-db createdb -U rag_app rag_test
  RAG_SERVICE_TEST_DATABASE_URL=postgresql+psycopg://rag_app:rag_app@localhost:5472/rag_test .venv/bin/pytest tests/repositories
  ```

  Never point it at `rag`: the tests truncate the tables and downgrade the schema to base.

## How to use from the factory

Lessons live in the collection `factory-lessons`. Metadata: `kind` (`lesson|retro|convention`),
`service`, `job`, `tags` (list of strings); `source` is the lesson id or file path.

```bash
BASE=http://localhost:50005/rag-service/v1

# Once: create the collection.
curl -s -X POST "$BASE/collections" -H 'Content-Type: application/json' \
  -d '{"name":"factory-lessons","description":"Accepted factory lessons"}'

# Store or update a lesson (204, no body, on create, update and unchanged).
curl -s -X PUT "$BASE/collections/factory-lessons/documents" -H 'Content-Type: application/json' \
  -d '{"source":"lesson-001","title":"Liquibase is additive",
       "content":"# Liquibase\n\nNever edit an existing changeset; add a new one.",
       "metadata":{"kind":"lesson","service":"identity","job":"001-add-users","tags":["db","liquibase"]}}'

# Before a model call: fetch the lessons relevant to the task, for one service only
# (204, no body, when nothing matches).
curl -s -X POST "$BASE/collections/factory-lessons/search" -H 'Content-Type: application/json' \
  -d '{"query":"how do I change an existing table","top_k":5,"filter":{"service":"identity"}}'
```

`mode` is `hybrid` (default), `vector` or `keyword`; `min_score` drops weaker hits (scores differ per
mode: RRF for hybrid, cosine similarity for vector, `ts_rank_cd` for keyword).

Conventions: `CLAUDE.md`. Built with the software factory: `/software-factory run`.
