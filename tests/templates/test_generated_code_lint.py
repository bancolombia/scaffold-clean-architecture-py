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
from tests.gateway_sources import write_gateway

_TEMPLATES_ROOT = Path(__file__).resolve().parents[2] / "src" / "scaffold_ca_python" / "templates"

_OPENAPI = (
    "openapi: '3.0.0'\ninfo:\n  title: T\n  version: '1'\npaths:\n"
    "  /items:\n    get:\n      responses:\n        '200':\n          description: OK\n"
)

# Not a CLI command: replaces a model's empty gateway with one that declares abstract methods.
_WRITE_GATEWAY = "write-gateway"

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
    # Gateways that declare abstract methods: every adapter and use-case fake gets stubs and imports.
    "gateway_methods": (
        ("gm", "--name", "book"),
        ("gm", "--name", "ledger"),
        ("gm", "--name", "order"),
        ("gm", "--name", "vault"),
        ("gm", "--name", "item"),
        ("gm", "--name", "note"),
        ("gm", "--name", "shelf"),
        (_WRITE_GATEWAY, "book"),
        (_WRITE_GATEWAY, "ledger"),
        (_WRITE_GATEWAY, "order"),
        (_WRITE_GATEWAY, "vault", "secrets"),
        (_WRITE_GATEWAY, "item"),
        (_WRITE_GATEWAY, "note", "minimal"),
        (_WRITE_GATEWAY, "shelf", "generic"),
        ("guc", "--name", "create_order", "--uses", "book_repository,order_repository"),
        ("gda", "--type", "sqlalchemy", "--gateway", "book_repository"),
        ("gda", "--type", "psycopg", "--gateway", "ledger_repository"),
        ("gda", "--type", "rest-consumer", "--gateway", "order_repository"),
        ("gda", "--type", "secrets", "--gateway", "vault_repository"),
        ("gda", "--type", "generic", "--name", "item_adapter", "--gateway", "item_repository"),
        ("gda", "--type", "generic", "--name", "note_adapter", "--gateway", "note_repository"),
        ("gda", "--type", "generic", "--name", "shelf_adapter", "--gateway", "shelf_repository"),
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
        if args[0] == _WRITE_GATEWAY:
            write_gateway(project, args[1], variant=args[2] if len(args) > 2 else "full")
            continue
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


_STUB_SIGNATURES = (
    "    async def find_all(self) -> list[{cls}]:\n",
    "    async def find_by_id(self, item_id: int, /, *, include_deleted: bool = False) -> {cls} | None:\n",
    "    def count(self, since: date | None = None, *tags: str, **filters: str) -> int:\n",
    "    async def save_many(self, items: Sequence[{cls}], *, batch_size: int) -> None:\n",
    "    async def find_by_title_and_author_with_a_long_name(\n        self,\n        title: str,\n",
    "    @property\n    def label(self) -> str:\n",
)


def test_gateway_methods_get_stubs_and_tests(generated: tuple[dict[str, Path], set[str]]) -> None:
    project = generated[0]["gateway_methods"]
    pkg = project / "src" / "lint_gateway_methods"
    tests = project / "src" / "tests"
    adapters = {
        "Book": ("sqlalchemy/sqlalchemy_repository.py", "sqlalchemy/test_sqlalchemy_adapter.py"),
        "Ledger": ("psycopg/psycopg_repository.py", "psycopg/test_psycopg_adapter.py"),
        "Order": ("rest_consumer/rest_consumer.py", "rest_consumer/test_rest_consumer.py"),
        "Item": ("item_adapter/adapter.py", "item_adapter/test_item_adapter.py"),
    }
    for cls, (adapter, test) in adapters.items():
        source = (pkg / "infrastructure" / "driven_adapters" / adapter).read_text(encoding="utf-8")
        for signature in _STUB_SIGNATURES:
            assert signature.format(cls=cls) in source, f"{adapter}: missing {signature!r}"
        assert "def describe" not in source, "a method with a body is not abstract and gets no stub"
        sync_stub = "    def count(self, since: date | None = None, *tags: str, **filters: str) -> int:\n        raise"
        assert sync_stub in source, f"{adapter}: the access hint is only for async stubs"
        test_source = (tests / "infrastructure" / "driven_adapters" / test).read_text(encoding="utf-8")
        for name in ("find_all", "find_by_id", "count", "save_many", "label"):
            assert f"def test_{name}_raises_not_implemented(" in test_source, f"{test}: no test for {name}"

    secrets = (pkg / "infrastructure" / "driven_adapters" / "secrets" / "secrets_adapter.py").read_text("utf-8")
    assert secrets.count("async def get_secret(") == 1, "the adapter's own get_secret implements the gateway method"
    assert "    async def rotate(self, secret_name: str) -> None:\n" in secrets

    for fake_test in (
        tests / "domain" / "usecase" / "test_create_order_usecase.py",
        tests / "application" / "config" / "usecases" / "test_create_order_usecase.py",
    ):
        source = fake_test.read_text(encoding="utf-8")
        for cls in ("Book", "Order"):
            assert f"class _Fake{cls}Repository({cls}Repository):" in source
            assert f"    async def find_all(self) -> list[{cls}]:\n" in source
        assert "from collections.abc import Sequence\nfrom datetime import date\n" in source


def test_every_python_template_is_linted(generated: tuple[dict[str, Path], set[str]]) -> None:
    all_templates = {p.relative_to(_TEMPLATES_ROOT).as_posix() for p in _TEMPLATES_ROOT.rglob("*.py.jinja2")}
    missing = sorted(all_templates - generated[1] - set(_EXCLUDED))
    assert not missing, "Python templates not exercised by any lint scenario:\n" + "\n".join(missing)
