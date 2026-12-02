# Research: Generated-Code QA Fixes

Evidence gathered on 2026-12-02 from `FINDINGS_QA.md` (pipeline 58571), `scaffolder-azure-pipeline.yaml`, the codebase and isolated probes.

## R-1: Why the pipeline sees I001 and our e2e does not

**Finding**:
- `auto_format_project` (`commands/_shared.py`) runs `[sys.executable, "-m", "ruff", ...]` with `check=False, capture_output=True` and only returns early on `FileNotFoundError`.
- `ruff` is in the CLI's `tests` dependency group, not in `[project.dependencies]`, so a `uv tool install` / `pipx` environment has no `ruff` module: every call exits 1 with "No module named ruff" and nothing is printed.
- `tests/e2e/conftest.py` invokes the CLI in-process through `CliRunner`, so `sys.executable` is the dev `.venv` (which has ruff) and the clean-up masks the template defects.

**Decision**: fix the templates (R-2), ship ruff at runtime and warn when it is unavailable (DD-2, DD-3), and add an e2e path through an installed tool (DD-5).

## R-2: Template defects (raw rendering, verified with `ruff check --select I`)

| Template | Variant | Defect |
|---|---|---|
| `driven_adapter/sqlalchemy/sqlalchemy_repository.py.jinja2` | with gateway | `{% endif -%}` eats the blank lines; first-party gateway import follows `from sqlalchemy.ext.asyncio import …` with no blank line; one blank line before the decorator |
| same | without gateway | one blank line before the decorator |
| `driven_adapter/rest_consumer/rest_consumer.py.jinja2` | without gateway | one blank line between `import wireup` and the decorator |
| same | with gateway | first-party import directly after `import wireup` |
| `entry_point/mcp/app.py.jinja2` | `--with-resources` and/or `--with-prompts` | separate `from <pkg>.…mcp_server import resources/prompts` lines; isort merges same-module imports into one sorted line |

Reference pattern without defects: `driven_adapter/psycopg/psycopg_repository.py.jinja2` (both variants pass ruff).

`tests/factory/driven_adapters/test_da_rest_consumer.py:190-208` asserts the defective layout and must be updated; `tests/templates/test_entry_point_templates.py:573` asserts `"mcp_server import routes, tools"` and must accept the merged line.

## R-3: Starlette TestClient warning

**Finding**: Starlette 1.10 emits `StarletteDeprecationWarning("Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.")` on import of `starlette.testclient`. Its MRO is `StarletteDeprecationWarning → UserWarning`, so the generated filter `ignore:.*httpx.*:DeprecationWarning` does not match. Probes with `starlette==1.10.0`: with only `httpx` → warning; with only `httpx2` → none; with both → none, and `TestClient(...).get(...)` works.

**Decision**: add `httpx2~=2.17.0` (latest on PyPI 2026-12-02: 2.17.0) to the test group of `restapi`, `mcp` and `agent`. Filtering the warning was rejected because it hides the deprecation; migrating the REST consumer client stays out of scope (`docs/issue-httpx2-migration.md`).

## R-4: The two runs that never produced an artifact

**Finding**: both failed in "Generate Python Project" with exit 1:
- `ledger_api`: `gm --name ledger_entry` creates `ledger_entry_repository`, but the payload requests `gda --type psycopg --gateway ledger_repository`.
- `commerce_api`: models `product`, `cart`; payload requests `--gateway inventory_repository`.

The CLI behaved as designed. **Decision**: improve the hint (DD-7) and report the payload fix to the pipeline owners; no behavior change.

## R-5: Building and installing the CLI in e2e

**Decision**: `uv build --wheel --out-dir <tmp>` from the repo root (version comes from git tags via uv-dynamic-versioning), then `uv tool install <wheel>` with `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` set to temp dirs and `VIRTUAL_ENV` removed, so the user's tool directory is untouched. Locally behind the corporate proxy this needs `UV_SYSTEM_CERTS=1`, like the rest of the e2e suite.

**Alternatives considered**: `uvx --from <wheel>` (re-resolves per call, slower); `pip install` into a fresh venv (does not mirror the documented install mode).
