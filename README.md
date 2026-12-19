# rag-service

FastAPI service, port 50005, API under `/rag-service` (docs: `/rag-service/docs`).

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn app.main:app --reload --port 50005
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest --cov=app
```

Conventions: `CLAUDE.md`. Built with the software factory: `/software-factory run`.
