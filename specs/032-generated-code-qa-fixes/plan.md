# Implementation Plan: Generated-Code QA Fixes

**Branch**: `feature/032-generated-code-qa-fixes` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/032-generated-code-qa-fixes/spec.md`

## Summary

Make generated code lint-clean by construction and make the post-generation clean-up reliable in tool installs. Three templates are fixed (SQLAlchemy repository, REST consumer adapter, MCP composition root). A fast guard test generates projects through every command variant with the clean-up disabled and lints them with the generated project's own ruff configuration, also checking that every Python template was exercised. `ruff` becomes a runtime dependency of the CLI and `auto_format_project` warns when it cannot run. A new end-to-end module installs the built wheel as an isolated `uv tool` and drives the real `scaffold` executable. Entry points that generate `TestClient` tests add `httpx2` to the test group, and the gateway-not-found hint lists the gateways that exist.

## Technical Context

**Language/Version**: Python 3.13+

**Primary Dependencies**: Typer, Rich, Jinja2, Pydantic, ruff 0.16.x (new runtime dependency); generated projects gain `httpx2` 2.17.x in their test group

**Storage**: N/A

**Testing**: pytest + pytest-cov; new fast guard in `tests/templates/`; new e2e module using `uv build` + `uv tool install`

**Target Platform**: Linux/macOS developer machines and CI (GitHub Actions; the Azure pipeline is the external consumer)

**Project Type**: CLI code-generation tool

**Performance Goals**: Guard test adds a few seconds to the default suite (≈ 9 small projects generated in-process + one ruff run each); installed-tool e2e adds one wheel build and install per session

**Constraints**: Generated file lists unchanged (dry-run baseline identical); generated project's lint configuration unchanged; Principle VIII (no real `uv` outside `tests/e2e/`)

**Scale/Scope**: 3 templates, 4 source modules, 1 dependency, ~4 test modules, 1 e2e module, docs

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Clean Architecture | ✅ Pass | No change to generated layering; template fixes are import ordering only |
| II. Template-Driven Code Generation | ✅ Pass | Fixes stay inside Jinja2 templates; the guard strengthens "templates MUST have dedicated tests" with lint assertions |
| III. Full Command Parity | ✅ Pass | No command added or removed |
| IV. Python-First Idioms | ✅ Pass | ruff remains the sole formatter; now also shipped at runtime |
| V. Test-First Development | ✅ Pass | Guard, warning, hint and installed-tool tests are written first and must fail on the current code (the guard reproduces the three I001 findings) |
| VI. Developer Experience | ✅ Pass | New warning has a resolution hint; gateway-not-found hint becomes actionable |
| VII. Git Workflow | ✅ Pass | `feature/032-generated-code-qa-fixes` |
| VIII. Clean Code & Fast Tests | ✅ Pass | The guard spawns only `python -m ruff` (fast subprocess, allowed in unit tests); real `uv build`/`uv tool install` live in `tests/e2e/` behind `pytestmark = pytest.mark.e2e` |

**Constitution Check Result: PASS** — re-checked after Phase 1 design: PASS.

## Project Structure

### Documentation (this feature)

```text
specs/032-generated-code-qa-fixes/
├── plan.md
├── research.md
├── data-model.md
├── contracts/cli-behavior.md
├── quickstart.md
└── tasks.md            # /speckit-tasks
```

### Source Code

```text
pyproject.toml                                         # ruff~=0.16.8 in [project.dependencies]; uv.lock refreshed
src/scaffold_ca_python/
├── commands/
│   ├── _shared.py                                     # _ruff_available(), warning in auto_format_project, list_gateways(), gateway_not_found_hint()
│   ├── generate_driven_adapter.py                     # use gateway_not_found_hint
│   └── generate_use_case.py                           # use gateway_not_found_hint
├── factory/
│   ├── dependencies.py                                # HTTPX2 = "httpx2~=2.17.0"
│   └── entry_points/{ep_restapi,ep_mcp,ep_agent}.py   # add HTTPX2 to group "test"
└── templates/
    ├── driven_adapter/sqlalchemy/sqlalchemy_repository.py.jinja2
    ├── driven_adapter/rest_consumer/rest_consumer.py.jinja2
    └── entry_point/mcp/app.py.jinja2

tests/
├── templates/test_generated_code_lint.py              # NEW guard (fast)
├── templates/test_entry_point_templates.py            # MCP import assertion updated
├── factory/driven_adapters/test_da_rest_consumer.py   # layout assertions updated
├── commands/test_shared.py                            # auto-format warning tests
├── commands/test_behavior_contract.py                 # gateway hint tests
├── commands/test_generate_entry_point.py              # httpx2 in test group
├── e2e/conftest.py                                    # installed_scaffold fixture; pytest output must not contain the warning
└── e2e/test_installed_cli.py                          # NEW installed-tool scenarios

README.md, CONTRIBUTING.md
```

**Structure Decision**: Single project; changes follow existing modules.

## Complexity Tracking

> No constitution violations requiring justification.

## Design Decisions

### DD-1: Guard generates real projects instead of rendering templates in isolation

`tests/templates/test_generated_code_lint.py` builds a handful of projects in-process with `CliRunner` (one per entry-point type, since only one server type is allowed per project), covering every adapter type with and without `--gateway`, `guc --uses`, `gh`, MCP flag combinations, `--add-tool` and `--swagger`. The clean-up is disabled by monkeypatching `_shared._ruff_available` to return `False`, so the files on disk are the raw renderings. Each project is linted with `sys.executable -m ruff check .` and `ruff format --check .` from its root, which picks up the generated `pyproject.toml` `[tool.ruff]` configuration (FR-001's reference). A recorder wrapped around `TemplateRenderer.render` collects every template name used; a final test asserts that every `*.py.jinja2` under `src/scaffold_ca_python/templates/` was rendered, except an explicit `_EXCLUDED` mapping with reasons (the `upgrades/dependency_injector_to_wireup/*` templates, which only `scaffold up` renders on 0.5.0 projects and `tests/e2e/test_legacy_upgrade.py` covers).

**Rationale**: Rendering templates in isolation would require hand-built contexts per template and could drift from what commands actually pass. Driving the commands tests real context assembly and appended fragments (wiring stubs, tool stubs, `conftest.py`) at the cost of a few seconds.

### DD-2: Single switch for the clean-up — `_ruff_available()`

`auto_format_project` first calls `_ruff_available()` (`importlib.util.find_spec("ruff") is not None`). When it is `False`, it prints a yellow warning with the manual command and returns. All five call sites (`_shared.build_and_persist`, `generate_entry_point`, `add_mcp_tool`, `delete_module`, `update_project`) go through the same function object, so one patch point serves both the guard (DD-1) and the warning tests.

**Rationale**: Today a missing module surfaces only as a non-zero exit inside a `capture_output=True` call. Checking for the module up front makes the failure explicit and keeps `auto_format_project` simple (complexity ≤ 10).

### DD-3: ruff as a runtime dependency pinned to the generated project's minor version

`[project.dependencies]` gains `ruff~=0.16.8`; the generated `pyproject_toml.jinja2` keeps `ruff==0.16.8` in its `dev` group. The `tests` group keeps `ruff>=0.16.8`.

**Rationale**: Clean-up and the generated project's own `ruff check` must agree on sorting and formatting; the same minor version guarantees that.

### DD-4: Template fixes reuse the psycopg pattern

The SQLAlchemy repository and REST consumer templates adopt the layout of `psycopg_repository.py.jinja2`: a literal blank line after the third-party group, the optional gateway import as the first line of an always-present first-party block, and `{% endif -%}` followed directly by code so the static blank line plus the newline after `{% if %}` yields two blank lines before the decorator. When a template has no other first-party import, the gateway branch carries its own leading blank line. The MCP composition root builds one import from a sorted list (`prompts`, `resources`, `routes`, `tools` as selected).

### DD-5: Installed-tool e2e

`tests/e2e/conftest.py` gains a session fixture `installed_scaffold`: `uv build --wheel --out-dir <tmp>/dist` from the repo root, then `uv tool install <wheel>` with `UV_TOOL_DIR`/`UV_TOOL_BIN_DIR` pointing to temp dirs and `VIRTUAL_ENV` removed; it returns the `scaffold` executable path. If either step fails, `pytest.fail` when `CI` is set, else `pytest.skip` with stderr (clarification 2026-12-02). `tests/e2e/test_installed_cli.py` (`pytestmark = pytest.mark.e2e`) runs two scenarios through that executable — `restapi` + `gm book` + `gda sqlalchemy --driver postgresql --gateway book_repository` + `gda rest-consumer`, and `mcp --with-resources --with-prompts` + `gm order` + `gda rest-consumer` — then `uv_sync_project` and `run_quality_checks`.

### DD-6: Warning check for every e2e scenario

`run_quality_checks` (`tests/e2e/conftest.py`) asserts that the generated project's `pytest` output does not contain `StarletteDeprecationWarning`. Every existing scenario with an entry point therefore guards US4. The check is a keyword-only flag (`forbid_testclient_warning=True`); `tests/e2e/test_legacy_upgrade.py` passes `False` because `scaffold up` migrates dependency injection only and does not add `httpx2` to 0.5.0 projects (out of scope).

### DD-7: Shared gateway hint

`_shared.list_gateways(src_pkg_root) -> list[str]` returns sorted module names under `domain/model/*/gateways/` (excluding `__init__`). `_shared.gateway_not_found_hint(src_pkg_root, retry: str) -> str` returns either `Available gateways: a, b. 'scaffold gm --name <model>' creates '<model>_repository'.` or `No gateways yet. Run 'scaffold gm --name <model>' to create one.`, followed by the command-specific retry text. Both `generate_driven_adapter.py` and `generate_use_case.py` use it; the error line itself is unchanged.
