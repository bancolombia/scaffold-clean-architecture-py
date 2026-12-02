# Contract: CLI Behavior Changes

**Feature**: 032-generated-code-qa-fixes | **Date**: 2026-12-02

## Post-generation clean-up

| Situation | Behavior |
|---|---|
| ruff importable (normal case, now always true for packaged installs) | Imports sorted and files formatted silently, as today |
| ruff not importable | Command still exits 0; prints `⚠ ruff is not available, so generated files were not formatted.` with hint `Run 'uv run ruff check --select I --fix . && uv run ruff format .' in the project.` |

## Gateway not found (`gda --gateway`, `guc --uses`)

Error line unchanged: `Gateway '<name>' not found in domain/model/*/gateways/.` Exit code 1.

| Project state | Hint |
|---|---|
| Gateways exist | `Available gateways: cart_repository, product_repository. 'scaffold gm --name <model>' creates '<model>_repository'.` (+ for `guc`: ` Then retry with --uses <name>.`) |
| No gateways | `No gateways yet. Run 'scaffold gm --name <model>' to create one.` (+ same retry suffix for `guc`) |

## Generated dependencies

| Command | Change |
|---|---|
| `gep --type restapi`, `--type mcp`, `--type agent` | `httpx2~=2.17.0` added to `[dependency-groups.test]` |
| All others | Unchanged |

## Generated code layout

| Template variant | Contract |
|---|---|
| `sqlalchemy_repository.py`, `rest_consumer.py` (± gateway) | Third-party and first-party import groups separated by one blank line; two blank lines before the class decorator |
| MCP `application/app.py` (any combination of `--with-resources`/`--with-prompts`) | One `from <pkg>.infrastructure.entry_points.mcp_server import …` line with names sorted alphabetically |
| Every `*.py.jinja2` (except documented exclusions) | Raw rendering passes `ruff check .` and `ruff format --check .` with the generated `pyproject.toml` configuration |

Generated file lists (dry-run baseline) do not change.
