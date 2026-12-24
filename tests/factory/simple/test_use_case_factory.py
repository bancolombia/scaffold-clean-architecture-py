"""Tests for UseCaseFactory."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from scaffold_ca_python.core.gateway_contract import GatewayContract
from scaffold_ca_python.core.module_builder import ModuleBuilder
from scaffold_ca_python.factory.simple.use_case_factory import UseCaseFactory, _gateway_context
from scaffold_ca_python.models.context import ModuleContext, ProjectContext
from tests.gateway_sources import STUB_SIGNATURES, read_contract
from tests.helpers import write_minimal_pyproject


def _project_ctx() -> ProjectContext:
    return ProjectContext(name="ms-demo")


def _module_ctx(project: ProjectContext) -> ModuleContext:
    return ModuleContext(name="create-order", project=project)


def test_use_case_files_queued_in_dry_run(tmp_path: Path) -> None:
    """Verify UseCaseFactory.build() queues expected files."""
    write_minimal_pyproject(tmp_path)
    project = _project_ctx()
    builder = ModuleBuilder(project_root=tmp_path, project_ctx=project, module_ctx=_module_ctx(project), dry_run=True)

    from scaffold_ca_python.factory.simple.use_case_factory import UseCaseFactory

    factory = UseCaseFactory()
    factory.build(builder)

    preview = builder.persist()

    # Verify all use case files are queued:
    # - src: create_order_usecase.py
    # - tests: test_create_order_usecase.py

    src_dir = tmp_path / "src" / "ms_demo" / "domain" / "usecase"
    test_dir = tmp_path / "src" / "tests" / "domain" / "usecase"

    expected_files = [
        src_dir / "create_order_usecase.py",
        test_dir / "test_create_order_usecase.py",
    ]

    for expected in expected_files:
        assert expected in preview, f"Expected {expected.relative_to(tmp_path)} in preview"


def test_use_case_no_dependencies_injected(tmp_path: Path) -> None:
    """Verify UseCaseFactory does not add dependencies."""
    write_minimal_pyproject(tmp_path)
    project = _project_ctx()
    builder = ModuleBuilder(project_root=tmp_path, project_ctx=project, module_ctx=_module_ctx(project), dry_run=False)

    from scaffold_ca_python.factory.simple.use_case_factory import UseCaseFactory

    factory = UseCaseFactory()
    factory.build(builder)

    _ = builder.persist()
    pyproject = (tmp_path / "pyproject.toml").read_text(encoding="utf-8")

    # Verify no dependencies added
    assert "boto3" not in pyproject, "Unexpected boto3 in pyproject.toml"
    assert "httpx" not in pyproject, "Unexpected httpx in pyproject.toml"


_FAKE_FILES = (
    Path("src/tests/domain/usecase/test_create_order_usecase.py"),
    Path("src/tests/application/config/usecases/test_create_order_usecase.py"),
)


def _build_with_gateways(root: Path, gateways: list[dict[str, object]]) -> dict[Path, str]:
    root.mkdir()
    write_minimal_pyproject(root)
    project = _project_ctx()
    builder = ModuleBuilder(project_root=root, project_ctx=project, module_ctx=_module_ctx(project), dry_run=False)
    builder.add_param("gateways", gateways)
    UseCaseFactory().build(builder)
    return {p.relative_to(root): p.read_text(encoding="utf-8") for p in builder.persist() if p.suffix == ".py"}


def _contract(root: Path) -> GatewayContract:
    directory = root / "gateway"
    directory.mkdir()
    return read_contract(directory)


def _imported(source: str) -> list[tuple[str | None, str]]:
    tree = ast.parse(source)
    return [(node.module, alias.name) for node in tree.body if isinstance(node, ast.ImportFrom) for alias in node.names]


@pytest.mark.parametrize("fake_file", _FAKE_FILES, ids=["use_case_test", "factory_test"])
def test_fakes_get_a_stub_per_gateway_method(fake_file: Path, tmp_path: Path) -> None:
    files = _build_with_gateways(tmp_path / "out", [_gateway_context("book_repository", "book", _contract(tmp_path))])

    for signature in STUB_SIGNATURES:
        assert signature in files[fake_file]


@pytest.mark.parametrize("fake_file", _FAKE_FILES, ids=["use_case_test", "factory_test"])
def test_fakes_import_the_names_their_stubs_use(fake_file: Path, tmp_path: Path) -> None:
    files = _build_with_gateways(tmp_path / "out", [_gateway_context("book_repository", "book", _contract(tmp_path))])

    imported = _imported(files[fake_file])
    assert ("datetime", "date") in imported
    assert ("ms_demo.domain.model.book.book", "Book") in imported


@pytest.mark.parametrize("fake_file", _FAKE_FILES, ids=["use_case_test", "factory_test"])
def test_an_import_two_gateways_share_is_added_once(fake_file: Path, tmp_path: Path) -> None:
    contract = _contract(tmp_path)
    gateways = [
        _gateway_context("book_repository", "book", contract),
        _gateway_context("order_repository", "order", contract),
    ]

    files = _build_with_gateways(tmp_path / "out", gateways)

    assert _imported(files[fake_file]).count(("datetime", "date")) == 1


def test_only_the_files_with_fakes_change(tmp_path: Path) -> None:
    base = _build_with_gateways(tmp_path / "base", [_gateway_context("book_repository", "book", GatewayContract())])
    stubbed = _build_with_gateways(tmp_path / "out", [_gateway_context("book_repository", "book", _contract(tmp_path))])

    assert stubbed.keys() == base.keys()
    assert {path for path, text in stubbed.items() if text != base[path]} == set(_FAKE_FILES)


def test_gateways_without_methods_build_as_without_a_contract(tmp_path: Path) -> None:
    empty = _build_with_gateways(tmp_path / "empty", [_gateway_context("book_repository", "book", GatewayContract())])
    absent = _build_with_gateways(tmp_path / "absent", [_gateway_context("book_repository", "book")])

    assert empty == absent
