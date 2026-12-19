# CLAUDE.md — rag-service

Python 3.12 / FastAPI service. Built issue by issue by the software factory (`/software-factory
run`); the rules below are what every agent and every review holds the code to.

## Layout

```
app/
  main.py            create_app(): FastAPI app, every router under settings.api_prefix (/rag-service)
  config.py          Settings (pydantic-settings, env prefix RAG_SERVICE_), get_settings() cached
  api/<resource>.py  APIRouter per resource: HTTP only (parse, call the service, map the result)
  schemas/<resource>.py   Pydantic request/response models (<X>Create, <X>Update, <X>Response)
  services/<resource>.py  business logic; raises domain errors from app/errors.py, never HTTPException
  repositories/<resource>.py  persistence only (when the service has a database)
  models/<resource>.py    ORM models (SQLAlchemy 2, typed Mapped[...] columns)
  clients/<service>.py    outbound HTTP to another service (httpx), one module per callee
  errors.py          domain exceptions + the exception handlers main.py registers
  db.py              engine, session factory, get_session dependency (when there is a database)
tests/
  conftest.py        fixtures: TestClient(create_app()), dependency overrides
  test_<module>.py   one test module per app module with logic (api, services, clients, ...)
```

Create `schemas/`, `services/`, `repositories/`, `models/`, `clients/`, `errors.py`, `db.py` with
the first code that needs them; a module with no logic yet doesn't need one.

## Contract

The endpoints other services call (method, path, request and response fields, status codes) and
the test users. Keep it current in the same commit as the change.

| Method | Path | Request | Response | Errors |
|---|---|---|---|---|
| GET | `/rag-service/health` | - | `{"status": "UP"}` | - |

## Non-negotiable

- **Layers**: router → service → repository/client. Routers hold no logic and no SQL; services
  don't know HTTP (no `Request`, no `HTTPException`); repositories don't know HTTP or other
  services. Dependencies come in through `Depends(...)`, so tests override them.
- **Schemas**: every request body and response is a Pydantic model with `response_model` (or a
  typed return); never return ORM objects or raw dicts. Validation lives in the schema
  (`Field(min_length=..)`, validators), not in the router. Responses never leak internal ids,
  passwords, tokens or stack traces.
- **Status codes**: 201 + body on create, 200 on read/update, 204 on delete, 404 for a missing
  resource, 409 for a conflict, 422 for invalid input (FastAPI's own), 400 for a rule the input
  breaks. Domain errors map to them in one place: the handlers in `errors.py`, body
  `{"code": "<UPPER_SNAKE>", "message": "<text>"}`.
- **Paths**: plural nouns, kebab-case, under the prefix: `/rag-service/v1/<resources>/{id}`.
  Pagination: `page` (from 0) and `size` (default 20, max 100) query params, response
  `{"items": [...], "total": n, "page": p, "size": s}`.
- **Config**: everything environment-specific comes from `Settings` (env `RAG_SERVICE_*`); no URL,
  credential or port in code. Secrets never in the repo.
- **Typing**: every function has type hints; `Any` only where a library forces it.
- **Database** (when a feature needs one): SQLAlchemy 2.0 ORM, Postgres from the development repo,
  schema changes only through Alembic migrations (`alembic/versions/`, one per change, with a
  working `downgrade`); queries only in repositories, always parameterized (no f-string SQL).
- **Outbound calls**: `httpx` with a timeout, base URL from `Settings` (`RAG_SERVICE_<CALLEE>_URL`),
  in `clients/`; the caller's identity headers are passed on; a callee error becomes a domain error.
- **Auth** (when a feature needs it): Keycloak JWT from the development repo (realm `factory`),
  validated against its JWKS in one dependency (`app/security.py`); routers declare the role they
  need through that dependency, never by reading headers themselves.
- **Dependencies**: a new library goes into `pyproject.toml` with a lower bound; prefer the
  standard library and what is already there.

## Tests and checks

- pytest; `TestClient(create_app())` for routers, plain unit tests for services with the
  repository/client replaced (`app.dependency_overrides`, fakes or `unittest.mock`).
- Every module with logic the branch adds gets `tests/test_<module>.py` (the factory's gate
  checks it); every acceptance criterion gets at least one test, the error paths too.
- Coverage of `app/` ≥ 80 % (`--cov-fail-under=80`), never lower.
- `factory/checks.sh` (and CI) run: `ruff check .`, `ruff format --check .`, `pytest --cov=app
  --cov-fail-under=80`. Run them before every commit:
  `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest --cov=app`.

## Agent behavior

- **Language**: everything said to the user is Bosnian; code, docstrings, comments, commits English.
- **Subagents** don't inherit this file: every agent prompt starts by reading it.
- **Other services** are known from the development repo's `platform.md` and their contract
  (their CLAUDE.md `## Contract`), read only from `origin/main`
  (`git -C ../<service> show origin/main:CLAUDE.md`). Never their working tree, never an edit.
- **Git/infra**: no commit, push, `docker` or stack changes unless the user asks (the software
  factory's `/software-factory run` is that ask, for its own job branch).
- **Local run**: `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`, then
  `.venv/bin/uvicorn app.main:app --reload --port 50005`. The `development` repo provides
  Postgres and Keycloak (`dev-up`).
- **Markdown** files stay under 200 lines.
