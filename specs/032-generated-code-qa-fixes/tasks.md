# Tasks: Generated-Code QA Fixes

**Input**: Design documents from `specs/032-generated-code-qa-fixes/`

**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅, quickstart.md ✅

**Organization**: Tasks grouped by user story; tests first and failing before the matching implementation (Principle V). Test names, docstrings and template comments MUST NOT contain Spec Kit IDs (`tests/test_source_hygiene.py`, Principle VIII).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (US1–US5)

---

## Phase 1: Setup

- [X] T001 Add `ruff~=0.16.8` to `[project.dependencies]` in `pyproject.toml` (keep `ruff>=0.16.8` in the `tests` group) and refresh `uv.lock` with `UV_SYSTEM_CERTS=1 uv lock` (local TLS workaround only)
- [X] T002 [P] Add `HTTPX2 = "httpx2~=2.17.0"` to `src/scaffold_ca_python/factory/dependencies.py` (re-check the latest 2.17.x on PyPI first)

---

## Phase 2: Foundational — explicit clean-up switch

**Purpose**: `_ruff_available()` is the single patch point the US1 guard needs, and it carries the US2 warning.

- [X] T003 Write failing tests in `tests/commands/test_shared.py`: with `_shared._ruff_available` patched to `False`, `auto_format_project(tmp_path)` runs no subprocess and prints the warning and the manual command from `contracts/cli-behavior.md`; with it `True` and `subprocess.run` mocked, the three ruff commands run and nothing is printed
- [X] T004 Implement `_ruff_available() -> bool` (`importlib.util.find_spec("ruff") is not None`) in `src/scaffold_ca_python/commands/_shared.py`; `auto_format_project` calls it first and, when `False`, prints the yellow warning with the hint and returns; update its docstring (no more "silently skips")

**Checkpoint**: T003 green.

---

## Phase 3: User Story 1 — Generated code is lint-clean on its own (P1) 🎯 MVP

**Goal**: every template variant passes the generated project's `ruff check` and `ruff format --check` with clean-up disabled.

**Independent Test**: `uv run pytest tests/templates/test_generated_code_lint.py -v --no-cov`

### Tests for US1 (write first, verify they FAIL)

- [X] T005 [US1] Create `tests/templates/test_generated_code_lint.py`:
  - a `_SCENARIOS` table (data-model.md) run in-process with `CliRunner` after `ca`, with `monkeypatch.setattr(_shared, "_ruff_available", lambda: False)`:
    - `adapters_with_gateway`: `gm` for five models, `guc --uses` with two gateways, then `gda` for `rest-consumer`, `secrets`, `sqlalchemy`, `psycopg`, `generic --name …`, each with `--gateway`, plus `gh`;
    - `adapters_without_gateway`: the five `gda` types without `--gateway`;
    - `restapi_swagger`: `gep --type restapi --swagger <spec>`, with the OpenAPI file written first;
    - `mcp_plain`, `mcp_resources`, `mcp_prompts`, `mcp_resources_prompts`: the last one followed by `gep --type mcp --add-tool --name create_file --param path:str`;
    - `agent` and `generic_entry_point`;
  - each scenario asserts that `[sys.executable, "-m", "ruff", "check", "."]` and `[…, "format", "--check", "."]` exit 0 in the project root, printing ruff's output on failure;
  - a recorder wraps `TemplateRenderer.render` to collect template names; `test_every_python_template_is_linted` asserts that every `*.py.jinja2` under `src/scaffold_ca_python/templates/` was rendered, minus `_EXCLUDED = {"upgrades/dependency_injector_to_wireup/...": "<reason>"}`;
  - verify it fails today on `sqlalchemy_repository.py`, `rest_consumer.py` and MCP `application/app.py`.
- [X] T006 [P] [US1] Update the layout assertions in `tests/factory/driven_adapters/test_da_rest_consumer.py` (around lines 190–208) to the compliant layout: a blank line between `import wireup` and the first-party block, and two blank lines before the decorator, with and without a gateway
- [X] T007 [P] [US1] Update `tests/templates/test_entry_point_templates.py` (around line 573) so the MCP app renders one sorted `mcp_server import …` line for each flag combination (none, resources, prompts, both)
- [X] T008 [US1] Reproduce the pipeline on the current code (quickstart step 2, installed wheel) and record the I001 output in the PR notes; this proves that the fixes target the real failure

### Implementation for US1

- [X] T009 [P] [US1] Fix `src/scaffold_ca_python/templates/driven_adapter/sqlalchemy/sqlalchemy_repository.py.jinja2` with the psycopg pattern (research R-2, plan DD-4)
- [X] T010 [P] [US1] Fix `src/scaffold_ca_python/templates/driven_adapter/rest_consumer/rest_consumer.py.jinja2` with the same pattern
- [X] T011 [P] [US1] Fix `src/scaffold_ca_python/templates/entry_point/mcp/app.py.jinja2`: build the `mcp_server` import from a sorted list of the selected modules
- [X] T012 [US1] Fix any other template the guard reports; add an `_EXCLUDED` entry only for templates commands never render, each with its reason

**Checkpoint US1**: T005–T007 green; `tests/factory/test_dry_run_parity.py` unchanged and green.

---

## Phase 4: User Story 2 — Clean-up works in every install mode (P1)

**Goal**: the formatter ships with the CLI; a missing formatter is reported, not hidden.

**Independent Test**: `uv run pytest tests/commands/test_shared.py tests/test_packaging_dependencies.py --no-cov`

- [X] T013 [P] [US2] Add `tests/test_packaging_dependencies.py`: `pyproject.toml` `[project.dependencies]` contains a `ruff~=` requirement whose minor version matches the `ruff==` pin in `templates/project/pyproject_toml.jinja2` (fails before T001)
- [X] T014 [US2] Confirm T001, T003, T004 and T013 are green together

**Checkpoint US2**: clean-up guaranteed in packaged installs; warning covered by T003.

---

## Phase 5: User Story 3 — End-to-end tests mirror real installs (P2)

**Goal**: scenarios run the real installed executable.

**Independent Test**: `UV_SYSTEM_CERTS=1 uv run pytest -m e2e --no-cov -rs tests/e2e/test_installed_cli.py`

- [X] T015 [US3] Add the session fixture `installed_scaffold` to `tests/e2e/conftest.py`:
  - `uv build --wheel --out-dir <tmp>/dist` from the repo root;
  - `uv tool install <wheel>` with `UV_TOOL_DIR`/`UV_TOOL_BIN_DIR` set to temp dirs and `VIRTUAL_ENV` removed;
  - on failure, `pytest.fail` if `os.environ.get("CI")`, else `pytest.skip`, including stderr in the message;
  - returns `<tmp>/bin/scaffold`.
- [X] T016 [US3] Create `tests/e2e/test_installed_cli.py` with `pytestmark = pytest.mark.e2e`; it runs each command through `subprocess.run([str(installed_scaffold), …], cwd=…, check=False)`, asserting exit 0 with output on failure. Two scenarios:
  - `restapi` + `gm book` + `gda sqlalchemy --driver postgresql --gateway book_repository` + `gda rest-consumer`;
  - `mcp --with-resources --with-prompts` + `gm order` + `gda rest-consumer`.

  Each ends with `uv_sync_project` and `run_quality_checks`.

**Checkpoint US3**: both scenarios green.

---

## Phase 6: User Story 4 — Entry-point tests without the httpx warning (P2)

**Goal**: `restapi`, `mcp` and `agent` add `httpx2` to the test group.

**Independent Test**: `uv run pytest tests/commands/test_generate_entry_point.py -k httpx2 --no-cov`

### Tests for US4 (write first, verify they FAIL)

- [X] T017 [P] [US4] In `tests/commands/test_generate_entry_point.py`, parametrize over `restapi`, `mcp` and `agent`: after `gep`, `[dependency-groups.test]` contains `httpx2~=` and `[project.dependencies]` does not; `--type generic` adds nothing
- [X] T018 [P] [US4] In `tests/e2e/conftest.py::run_quality_checks`, assert that the generated project's pytest output does not contain `StarletteDeprecationWarning`

### Implementation for US4

- [X] T019 [US4] Add `builder.add_dependency(HTTPX2, group="test")` next to the runtime dependency loop in `src/scaffold_ca_python/factory/entry_points/ep_restapi.py`, `ep_mcp.py` and `ep_agent.py`

**Checkpoint US4**: T017 green; the e2e scenarios with entry points stay green under T018.

---

## Phase 7: User Story 5 — Helpful error for unknown gateways (P3)

**Goal**: the hint lists the available gateways.

**Independent Test**: `uv run pytest tests/commands/test_behavior_contract.py -k gateway --no-cov`

### Tests for US5 (write first, verify they FAIL)

- [X] T020 [P] [US5] Add to `tests/commands/test_behavior_contract.py` the cases from `contracts/cli-behavior.md`:
  - `gm ledger_entry`, then `gda --type psycopg --gateway ledger_repository`: exit 1; the output contains `ledger_entry_repository` and `<model>_repository`;
  - `gm product`, `gm cart`, then `--gateway inventory_repository`: the hint lists `cart_repository, product_repository`, in that order;
  - with no models: the hint contains `No gateways yet`;
  - `guc --uses product_repository,inventory_repository`: exit 1, names `inventory_repository`, and lists the available gateways.

### Implementation for US5

- [X] T021 [US5] Add `list_gateways(src_pkg_root) -> list[str]` and `gateway_not_found_hint(src_pkg_root, *, retry: str = "") -> str` to `src/scaffold_ca_python/commands/_shared.py`, next to `find_gateway`; use them in `commands/generate_driven_adapter.py` (gateway-not-found branch) and `commands/generate_use_case.py` (`_validate_gateways`), keeping the error line and exit code unchanged

**Checkpoint US5**: T020 green.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T022 [P] `README.md`: in Installation, note that the CLI bundles ruff to sort imports and format the code it generates
- [X] T023 [P] `CONTRIBUTING.md` (Testing): describe the generated-code lint guard (`tests/templates/test_generated_code_lint.py`, and the `_EXCLUDED` rule) and the installed-tool e2e (`tests/e2e/test_installed_cli.py`)
- [X] T024 Run `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy --strict src`; fix findings
- [X] T025 Run `uv run pytest` (coverage ≥ 80 %); fix regressions
- [X] T026 Run `UV_SYSTEM_CERTS=1 uv run pytest -m e2e --no-cov -rs`; all scenarios pass
- [X] T027 Run quickstart steps 2–4 manually with the installed wheel; record the results
- [X] T028 Prepare the note for the pipeline owners (`python-scaffold.sh` payloads): `ledger_entry_repository` instead of `ledger_repository`; for `commerce_api`, add an `inventory` model or use `product_repository`/`cart_repository`

---

## Dependencies & Execution Order

- **Setup (T001–T002)** → **Foundational (T003–T004)** → stories.
- **US1** depends on T004, because the guard patches `_ruff_available`.
- **US2** depends on T001 and T004.
- **US3** depends on US1 and US2, which must be fixed for its scenarios to pass.
- **US4** depends on T002.
- **US5** is independent after the foundational phase.
- **Within each story:** the tests (T005–T007, T017–T018, T020) fail before their implementation.
- T015, T016 and T018 touch the e2e files: write them in sequence.

### Parallel Opportunities

- T002 can run alongside T001.
- T006 and T007; then T009, T010 and T011 (different templates).
- T013, T017 and T020 (different test files).
- T022 and T023.

## Implementation Strategy

1. **MVP:** Setup, Foundational and US1. This alone fixes the three lint failures.
2. US2, so the safety net works in packaged installs.
3. US3, the installed-tool e2e guard.
4. US4, then US5.
5. Polish, then the pipeline note.

## Notes

- Commit only when the user asks.
- `UV_SYSTEM_CERTS=1` is a local workaround; never add it to code or CI.
- Do not modify `FINDINGS_QA.md`, `scaffolder-azure-pipeline.yaml` or `docs/`.
