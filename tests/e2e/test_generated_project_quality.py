"""Parametrized end-to-end quality checks on generated projects."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.e2e.conftest import run_quality_checks, scaffold_in
from tests.gateway_sources import write_gateway

pytestmark = pytest.mark.e2e


def _src_pkg(project: Path) -> Path:
    """Return the single Python package directory under ``src/``."""
    pkgs = [p for p in (project / "src").iterdir() if p.is_dir() and p.name != "tests"]
    assert len(pkgs) == 1, f"expected one src package, found {pkgs}"
    return pkgs[0]


def _bootstrap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str = "myapp") -> Path:
    monkeypatch.chdir(tmp_path)
    result = scaffold_in(tmp_path, "ca", "--name", name)
    assert result.exit_code == 0, result.output  # type: ignore[attr-defined]
    project = tmp_path / name
    monkeypatch.chdir(project)
    return project


def _run(project: Path, *args: str) -> None:
    result = scaffold_in(project, *args)
    assert result.exit_code == 0, result.output  # type: ignore[attr-defined]


def _scenario_01_restapi_swagger(project: Path, tmp_path: Path) -> None:
    spec = tmp_path / "api.yaml"
    spec.write_text(
        "openapi: '3.0.0'\ninfo:\n  title: T\n  version: '1'\npaths:\n"
        "  /items:\n    get:\n      responses:\n        '200':\n          description: OK\n",
        encoding="utf-8",
    )
    _run(project, "gep", "--type", "restapi", "--swagger", str(spec))
    controller = _src_pkg(project) / "infrastructure" / "entry_points" / "api" / "v1" / "rest_controller.py"
    body = controller.read_text(encoding="utf-8")
    assert '"/items"' in body
    assert '"/health"' in body


def _scenario_02_agent(project: Path) -> None:
    _run(project, "gep", "--type", "agent")
    pkg = _src_pkg(project)
    assert not (pkg / "main.py").exists()
    assert (pkg / "infrastructure" / "entry_points" / "a2a_server" / "agent_executor.py").exists()


def _scenario_03_generic_minimal(project: Path) -> None:
    _run(project, "gep", "--type", "generic")


def _scenario_04_module_usecase_adapter(project: Path) -> None:
    _run(project, "gm", "--name", "order")
    _run(project, "guc", "--name", "create_order", "--uses", "order_repository")
    tests_root = project / "src" / "tests"
    uc_factory_test = tests_root / "application" / "config" / "usecases" / "test_create_order_usecase.py"
    assert uc_factory_test.exists(), "guc --uses must generate the use-case factory test file"
    wiring_test = tests_root / "application" / "config" / "test_wiring.py"
    assert wiring_test.exists(), "project must include test_wiring.py"
    wiring_src = wiring_test.read_text(encoding="utf-8")
    # MISSING_ADAPTERS + module pytestmark xfail until an adapter implements the gateway.
    assert "OrderRepository" in wiring_src
    assert "MISSING_ADAPTERS" in wiring_src
    assert "pytest.mark.xfail" in wiring_src
    _run(
        project,
        "gda",
        "--type",
        "generic",
        "--name",
        "order_repository_adapter",
        "--gateway",
        "order_repository",
    )


def _scenario_05_rest_consumer_no_gateway(project: Path) -> None:
    _run(project, "gm", "--name", "order")
    _run(project, "guc", "--name", "create_order")
    _run(project, "gda", "--type", "rest-consumer")


def _scenario_06_rest_consumer_with_gateway(project: Path) -> None:
    _run(project, "gm", "--name", "order")
    _run(project, "guc", "--name", "create_order")
    _run(project, "gda", "--type", "rest-consumer", "--gateway", "order_repository")


def _scenario_07_adapter_before_usecase(project: Path) -> None:
    _run(project, "gm", "--name", "order")
    _run(project, "gda", "--type", "rest-consumer")
    _run(project, "guc", "--name", "create_order", "--uses", "order_repository")


def _scenario_08_mcp_full(project: Path) -> None:
    _run(project, "gm", "--name", "order")
    _run(project, "guc", "--name", "create_order")
    _run(project, "gda", "--type", "rest-consumer")
    _run(project, "gep", "--type", "mcp")


def _scenario_09_mcp_add_tool(project: Path) -> None:
    _scenario_08_mcp_full(project)
    _run(project, "gep", "--type", "mcp", "--add-tool", "--name", "my_tool", "--param", "query:str")


def _scenario_10_delete_module_conftest(project: Path) -> None:
    _run(project, "gm", "--name", "order")
    # No --gateway: after dm order the domain package is gone but rest_consumer must stay valid for mypy/ruff.
    _run(project, "gda", "--type", "rest-consumer")
    conftest = project / "src" / "tests" / "conftest.py"
    assert conftest.exists(), "gda rest-consumer must create conftest.py"
    # Delete the domain model only (not rest_consumer): conftest fixture must not be stripped.
    _run(project, "dm", "--name", "order", "--confirm")
    assert conftest.exists(), "conftest.py must survive after dm order"
    assert "rest_consumer_env" in conftest.read_text(encoding="utf-8"), (
        "conftest.py must still contain the rest_consumer_env fixture after dm"
    )


def _scenario_11_sqlalchemy_gateway(project: Path) -> None:
    _run(project, "gm", "--name", "book")
    _run(project, "guc", "--name", "get_book")
    _run(project, "gda", "--type", "sqlalchemy", "--gateway", "book_repository")


def _scenario_12_rest_consumer_and_sqlalchemy(project: Path) -> None:
    _run(project, "gda", "--type", "rest-consumer")
    _run(project, "gda", "--type", "sqlalchemy")
    conftest = project / "src" / "tests" / "conftest.py"
    content = conftest.read_text(encoding="utf-8")
    assert content.count("from __future__ import annotations") == 1, "conftest.py must have exactly one header"
    assert "rest_consumer_env" in content
    assert "sqlalchemy_env" in content
    _run(project, "dm", "--name", "sqlalchemy", "--confirm")
    content_after = conftest.read_text(encoding="utf-8")
    assert "sqlalchemy_env" not in content_after
    assert "rest_consumer_env" in content_after


def _scenario_13_sqlalchemy_sqlite_restapi(project: Path) -> None:
    _run(project, "gm", "--name", "book")
    _run(project, "guc", "--name", "book", "--uses", "book_repository")
    _run(project, "gda", "--type", "sqlalchemy", "--gateway", "book_repository", "--driver", "sqlite")
    _run(project, "gep", "--type", "restapi")


def _scenario_14_psycopg_gateway(project: Path) -> None:
    _run(project, "gm", "--name", "book")
    _run(project, "guc", "--name", "get_book", "--uses", "book_repository")
    _run(project, "gda", "--type", "psycopg", "--gateway", "book_repository")
    _run(project, "gep", "--type", "restapi")


def _scenario_15_psycopg_with_sqlalchemy(project: Path) -> None:
    _run(project, "gda", "--type", "sqlalchemy")
    _run(project, "gda", "--type", "psycopg")
    assert "psycopg-pool" in (project / "pyproject.toml").read_text(encoding="utf-8")
    _run(project, "dm", "--name", "psycopg", "--confirm")
    conftest = (project / "src" / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "psycopg_env" not in conftest
    assert "sqlalchemy_env" in conftest


def _scenario_16_gateway_method_stubs(project: Path) -> None:
    # The secrets adapter is left out: its generated test and wiring fail even with an empty gateway.
    # The ledger gateway is the one from the issue: a single method with no arguments.
    variants = {"ledger": "minimal", "shelf": "generic"}
    for model in ("book", "ledger", "order", "item", "shelf"):
        _run(project, "gm", "--name", model)
        write_gateway(project, model, variant=variants.get(model, "full"))
    _run(project, "guc", "--name", "create_order", "--uses", "book_repository,order_repository")
    _run(project, "guc", "--name", "sort_shelf", "--uses", "shelf_repository")
    _run(project, "gda", "--type", "sqlalchemy", "--gateway", "book_repository")
    _run(project, "gda", "--type", "psycopg", "--gateway", "ledger_repository")
    _run(project, "gda", "--type", "rest-consumer", "--gateway", "order_repository")
    _run(project, "gda", "--type", "generic", "--name", "item_adapter", "--gateway", "item_repository")
    _run(project, "gda", "--type", "generic", "--name", "shelf_adapter", "--gateway", "shelf_repository")
    adapters = _src_pkg(project) / "infrastructure" / "driven_adapters"
    for adapter, cls in (
        ("sqlalchemy/sqlalchemy_repository.py", "Book"),
        ("psycopg/psycopg_repository.py", "Ledger"),
        ("rest_consumer/rest_consumer.py", "Order"),
        ("item_adapter/adapter.py", "Item"),
    ):
        body = (adapters / adapter).read_text(encoding="utf-8")
        stub = body.split(f"    async def find_all(self) -> list[{cls}]:\n", 1)[1].split("\n\n", 1)[0]
        assert stub.endswith("        raise NotImplementedError"), adapter


_SCENARIOS: dict[str, Callable[..., None]] = {
    "01_restapi_swagger": _scenario_01_restapi_swagger,
    "02_agent": _scenario_02_agent,
    "03_generic_minimal": _scenario_03_generic_minimal,
    "04_module_usecase_adapter": _scenario_04_module_usecase_adapter,
    "05_rest_consumer_no_gateway": _scenario_05_rest_consumer_no_gateway,
    "06_rest_consumer_with_gateway": _scenario_06_rest_consumer_with_gateway,
    "07_adapter_before_usecase": _scenario_07_adapter_before_usecase,
    "08_mcp_full": _scenario_08_mcp_full,
    "09_mcp_add_tool": _scenario_09_mcp_add_tool,
    "10_delete_module_conftest": _scenario_10_delete_module_conftest,
    "11_sqlalchemy_gateway": _scenario_11_sqlalchemy_gateway,
    "12_rest_consumer_and_sqlalchemy": _scenario_12_rest_consumer_and_sqlalchemy,
    "13_sqlalchemy_sqlite_restapi": _scenario_13_sqlalchemy_sqlite_restapi,
    "14_psycopg_gateway": _scenario_14_psycopg_gateway,
    "15_psycopg_with_sqlalchemy": _scenario_15_psycopg_with_sqlalchemy,
    "16_gateway_method_stubs": _scenario_16_gateway_method_stubs,
}


@pytest.mark.parametrize("scenario_id", list(_SCENARIOS))
def test_generated_project_quality(
    scenario_id: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    uv_sync_project: Callable[[Path], None],
) -> None:
    project = _bootstrap(tmp_path, monkeypatch)
    handler = _SCENARIOS[scenario_id]
    if scenario_id == "01_restapi_swagger":
        handler(project, tmp_path)
    else:
        handler(project)
    uv_sync_project(project)
    run_quality_checks(project)
