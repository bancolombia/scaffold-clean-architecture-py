"""Generated projects must pass their own ruff config without the CLI's post-generation clean-up.

The clean-up is disabled on purpose: in tool installs it may not run, so the raw template
output is what users get.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel
from typer.testing import CliRunner

from scaffold_ca_python.cli import app
from scaffold_ca_python.commands import _shared
from scaffold_ca_python.core.template_renderer import TemplateRenderer

_TEMPLATES_ROOT = Path(__file__).resolve().parents[2] / "src" / "scaffold_ca_python" / "templates"

_OPENAPI = (
    "openapi: '3.0.0'\ninfo:\n  title: T\n  version: '1'\npaths:\n"
    "  /items:\n    get:\n      responses:\n        '200':\n          description: OK\n"
)

_SCENARIOS: dict[str, tuple[tuple[str, ...], ...]] = {
    "adapters_with_gateway": (
        ("gm", "--name", "book"),
        ("gm", "--name", "ledger"),
        ("gm", "--name", "order"),
        ("gm", "--name", "vault"),
        ("gm", "--name", "item"),
        ("guc", "--name", "create_order", "--uses", "book_repository,order_repository"),
        ("gh", "--name", "json_parser"),
        ("gda", "--type", "sqlalchemy", "--gateway", "book_repository"),
        ("gda", "--type", "psycopg", "--gateway", "ledger_repository"),
        ("gda", "--type", "rest-consumer", "--gateway", "order_repository"),
        ("gda", "--type", "secrets", "--gateway", "vault_repository"),
        ("gda", "--type", "generic", "--name", "item_adapter", "--gateway", "item_repository"),
    ),
    "adapters_without_gateway": (
        ("gda", "--type", "sqlalchemy", "--driver", "sqlite"),
        ("gda", "--type", "psycopg"),
        ("gda", "--type", "rest-consumer"),
        ("gda", "--type", "secrets"),
        ("gda", "--type", "generic", "--name", "cache_adapter"),
    ),
    "restapi_plain": (("gep", "--type", "restapi"),),
    "restapi_swagger": (("gep", "--type", "restapi", "--swagger", "openapi.yaml"),),
    "mcp_plain": (("gep", "--type", "mcp"),),
    "mcp_resources": (("gep", "--type", "mcp", "--with-resources"),),
    "mcp_prompts": (("gep", "--type", "mcp", "--with-prompts"),),
    "mcp_resources_prompts": (
        ("gep", "--type", "mcp", "--with-resources", "--with-prompts"),
        ("gep", "--type", "mcp", "--add-tool", "--name", "create_file", "--param", "path:str"),
    ),
    "agent": (("gep", "--type", "agent"),),
    "generic_entry_point": (("gep", "--type", "generic"),),
}

# Rendered only by `scaffold up` on 0.5.0 projects; they reproduce legacy files verbatim and
# are covered by tests/e2e/test_legacy_upgrade.py.
_EXCLUDED: dict[str, str] = {
    "upgrades/dependency_injector_to_wireup/restapi_app_0_5_0.py.jinja2": "legacy replica for scaffold up",
    "upgrades/dependency_injector_to_wireup/restapi_test_app_0_5_0.py.jinja2": "legacy replica for scaffold up",
}


def _generate(root: Path, name: str, commands: tuple[tuple[str, ...], ...], mp: pytest.MonkeyPatch) -> Path:
    runner = CliRunner()
    mp.chdir(root)
    result = runner.invoke(app, ["ca", "--name", name])
    assert result.exit_code == 0, result.output
    project = root / name
    mp.chdir(project)
    (project / "openapi.yaml").write_text(_OPENAPI, encoding="utf-8")
    for args in commands:
        result = runner.invoke(app, list(args))
        assert result.exit_code == 0, f"{' '.join(args)} failed:\n{result.output}"
    return project


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> tuple[dict[str, Path], set[str]]:
    rendered: set[str] = set()
    original = TemplateRenderer.render

    def recording_render(self: TemplateRenderer, template_name: str, context: BaseModel | dict[str, Any]) -> str:
        rendered.add(template_name)
        return original(self, template_name, context)

    projects: dict[str, Path] = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(_shared, "_ruff_available", lambda: False)
        mp.setattr(TemplateRenderer, "render", recording_render)
        for scenario, commands in _SCENARIOS.items():
            root = tmp_path_factory.mktemp(scenario)
            projects[scenario] = _generate(root, f"lint_{scenario}", commands, mp)
    return projects, rendered


def _ruff(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ruff", *args, "--no-cache", "."],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("scenario", list(_SCENARIOS))
def test_generated_project_passes_ruff_check(scenario: str, generated: tuple[dict[str, Path], set[str]]) -> None:
    result = _ruff(generated[0][scenario], "check")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("scenario", list(_SCENARIOS))
def test_generated_project_passes_ruff_format(scenario: str, generated: tuple[dict[str, Path], set[str]]) -> None:
    result = _ruff(generated[0][scenario], "format", "--check")
    assert result.returncode == 0, result.stdout + result.stderr


def test_every_python_template_is_linted(generated: tuple[dict[str, Path], set[str]]) -> None:
    all_templates = {p.relative_to(_TEMPLATES_ROOT).as_posix() for p in _TEMPLATES_ROOT.rglob("*.py.jinja2")}
    missing = sorted(all_templates - generated[1] - set(_EXCLUDED))
    assert not missing, "Python templates not exercised by any lint scenario:\n" + "\n".join(missing)
