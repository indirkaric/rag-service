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

The database is `RAG_SERVICE_DATABASE_URL` (default `postgresql+psycopg://rag_app:rag_app@localhost:5432/rag`).
Tests in `tests/repositories/` run against a real Postgres only when `RAG_SERVICE_TEST_DATABASE_URL`
is set; otherwise they skip. The Docker image bakes the model in and runs `alembic upgrade head`
before uvicorn.

**Local database:** the `development` repo must run `pgvector/pgvector:pg16` and create the `rag`
database and the `rag_app` role with the `vector` extension (see the PR that added this service).

## How to use from the factory

Lessons live in the collection `factory-lessons`. Metadata: `kind` (`lesson|retro|convention`),
`service`, `job`, `tags` (list of strings); `source` is the lesson id or file path.

```bash
BASE=http://localhost:50005/rag-service/v1

# Once: create the collection.
curl -s -X POST "$BASE/collections" -H 'Content-Type: application/json' \
  -d '{"name":"factory-lessons","description":"Accepted factory lessons"}'

# Store or update a lesson (201 created, 200 updated; 200 unchanged when nothing changed).
curl -s -X PUT "$BASE/collections/factory-lessons/documents" -H 'Content-Type: application/json' \
  -d '{"source":"lesson-001","title":"Liquibase is additive",
       "content":"# Liquibase\n\nNever edit an existing changeset; add a new one.",
       "metadata":{"kind":"lesson","service":"identity","job":"001-add-users","tags":["db","liquibase"]}}'

# Before a model call: fetch the lessons relevant to the task, for one service only.
curl -s -X POST "$BASE/collections/factory-lessons/search" -H 'Content-Type: application/json' \
  -d '{"query":"how do I change an existing table","top_k":5,"filter":{"service":"identity"}}'
```

`mode` is `hybrid` (default), `vector` or `keyword`; `min_score` drops weaker hits (scores differ per
mode: RRF for hybrid, cosine similarity for vector, `ts_rank_cd` for keyword).

Conventions: `CLAUDE.md`. Built with the software factory: `/software-factory run`.
