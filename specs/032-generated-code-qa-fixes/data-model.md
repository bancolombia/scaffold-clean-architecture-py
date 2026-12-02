# Data Model: Generated-Code QA Fixes

No persistent data. The feature introduces these test-time and runtime structures.

## Lint scenario (guard test)

| Field | Type | Meaning |
|---|---|---|
| `id` | `str` | pytest id, e.g. `adapters_with_gateway`, `mcp_resources_prompts` |
| `commands` | `tuple[tuple[str, ...], ...]` | CLI invocations run in order after `ca`, e.g. `("gda", "--type", "sqlalchemy", "--gateway", "book_repository")` |
| `files` | `dict[str, str]` | optional auxiliary files to create first (e.g. an OpenAPI spec for `--swagger`) |

Rule: across all scenarios, every `*.py.jinja2` template is rendered at least once, except entries in `_EXCLUDED: dict[str, str]` (template → reason).

## Installed tool (e2e)

| Field | Type | Meaning |
|---|---|---|
| executable | `Path` | `<tmp>/bin/scaffold` produced by `uv tool install` |
| tool dir | `Path` | `UV_TOOL_DIR`, isolated per session |

State: built once per session; on build/install failure → fail if `CI` set, else skip.

## Gateway listing (runtime)

`list_gateways(src_pkg_root) -> list[str]`: sorted stems of `domain/model/*/gateways/*.py`, excluding `__init__`. Empty list when no model exists.
