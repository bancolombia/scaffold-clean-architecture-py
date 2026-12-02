# Quickstart: Validate the QA Fixes

**Prerequisites**: Python 3.13+, uv, this repo on `feature/032-generated-code-qa-fixes`. Behind a corporate proxy, export `UV_SYSTEM_CERTS=1` locally.

## 1. Fast suite (guard included)

```bash
uv run ruff check src tests && uv run ruff format --check src tests && uv run mypy --strict src
uv run pytest
uv run pytest tests/templates/test_generated_code_lint.py -v --no-cov
```

**Expected**: all green; the guard lists one test per scenario plus the template-coverage test.

## 2. Reproduce the pipeline install mode

```bash
T=$(mktemp -d)
uv build --wheel --out-dir "$T/dist"
UV_TOOL_DIR="$T/tools" UV_TOOL_BIN_DIR="$T/bin" uv tool install "$T"/dist/*.whl
cd "$T" && "$T/bin/scaffold" ca --name books_api && cd books_api
"$T/bin/scaffold" gm --name book
"$T/bin/scaffold" gda --type sqlalchemy --driver postgresql --gateway book_repository
"$T/bin/scaffold" gda --type rest-consumer
"$T/bin/scaffold" gep --type restapi
uv sync && uv run pytest && uv run ruff check . && uv run mypy --strict src
```

**Expected**: every check passes; pytest output contains no `StarletteDeprecationWarning`; `pyproject.toml` lists `httpx2` under `[dependency-groups.test]`.

## 3. MCP payload

Repeat step 2 with `scaffold ca --name sales_smcp`, `gm --name order`, `gda --type rest-consumer`, `gep --type mcp --with-resources --with-prompts`.

**Expected**: `application/app.py` has a single sorted `mcp_server import prompts, resources, routes, tools` line; all checks pass.

## 4. Gateway hint

```bash
"$T/bin/scaffold" ca --name ledger_api && cd ledger_api
"$T/bin/scaffold" gm --name ledger_entry
"$T/bin/scaffold" gda --type psycopg --gateway ledger_repository
```

**Expected**: exit 1; hint lists `ledger_entry_repository` and the `<model>_repository` convention.

## 5. End-to-end

```bash
uv run pytest -m e2e --no-cov -rs
```

**Expected**: all scenarios pass, including `tests/e2e/test_installed_cli.py`.
