"""Stubs for a gateway's abstract methods, as every driven-adapter factory builds them."""

from __future__ import annotations

import ast
from dataclasses import dataclass, replace
from pathlib import Path
from typing import override

import pytest

from scaffold_ca_python.core.gateway_contract import GatewayContract
from scaffold_ca_python.core.module_builder import ModuleBuilder
from scaffold_ca_python.factory.driven_adapters import DRIVEN_ADAPTER_FACTORIES
from scaffold_ca_python.factory.driven_adapters.base import DrivenAdapterFactory, FileSpec
from scaffold_ca_python.factory.driven_adapters.da_generic import DrivenAdapterGeneric
from scaffold_ca_python.factory.driven_adapters.da_psycopg import DrivenAdapterPsycopg
from scaffold_ca_python.factory.driven_adapters.da_rest_consumer import DrivenAdapterRestConsumer
from scaffold_ca_python.factory.driven_adapters.da_secrets import DrivenAdapterSecrets
from scaffold_ca_python.factory.driven_adapters.da_sqlalchemy import DrivenAdapterSqlAlchemy
from scaffold_ca_python.models.context import ModuleContext, ProjectContext
from tests.gateway_sources import STUB_SIGNATURES, read_contract
from tests.helpers import write_minimal_pyproject

_FACTORIES = [
    DrivenAdapterGeneric,
    DrivenAdapterRestConsumer,
    DrivenAdapterSecrets,
    DrivenAdapterSqlAlchemy,
    DrivenAdapterPsycopg,
]
_IDS = [cls.template_pkg.rsplit("/", 1)[-1] for cls in _FACTORIES]


@dataclass(frozen=True)
class _Built:
    files: dict[Path, str]
    adapter: Path
    test: Path

    def imported(self, path: Path) -> set[tuple[str | None, str]]:
        tree = ast.parse(self.files[path])
        return {
            (node.module, alias.name) for node in tree.body if isinstance(node, ast.ImportFrom) for alias in node.names
        }


def _build(factory: DrivenAdapterFactory, root: Path, contract: GatewayContract | None) -> _Built:
    """Build *factory* bound to the book gateway (with *contract*, or none at all) under *root*."""
    root.mkdir()
    write_minimal_pyproject(root)
    project = ProjectContext(name="ms-demo")
    module = ModuleContext(name=factory.module_name("book") or "book", project=project)
    builder = ModuleBuilder(project_root=root, project_ctx=project, module_ctx=module, dry_run=False)
    gateway: dict[str, object] = {"name": "book_repository", "class_name": "BookRepository", "model_module": "book"}
    if contract is not None:
        gateway["contract"] = contract
    builder.add_param("gateway", gateway)
    factory.build(builder)
    paths = builder.persist()
    cls = type(factory)
    module_dir = factory.module_dir(builder)
    adapter_dest = next(dest for dest, tpl in cls.src_files if tpl == cls.adapter_template)
    test_dest = next(dest for dest, tpl in factory.test_file_specs(builder) if tpl == cls.adapter_test_template)
    return _Built(
        files={p.relative_to(root): p.read_text(encoding="utf-8") for p in paths if p.suffix == ".py"},
        adapter=(cls.adapter_src_dir(builder, module_dir) / adapter_dest).relative_to(root),
        test=(cls.adapter_test_dir(builder, module_dir) / test_dest).relative_to(root),
    )


def _contract(root: Path, extra_methods: str = "") -> GatewayContract:
    directory = root / "gateway"
    directory.mkdir()
    return read_contract(directory, extra_methods=extra_methods)


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_the_adapter_gets_a_stub_per_method(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    built = _build(factory_cls(), tmp_path / "out", _contract(tmp_path))

    for signature in STUB_SIGNATURES:
        assert signature in built.files[built.adapter]


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_the_adapter_imports_the_names_its_stubs_use(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    built = _build(factory_cls(), tmp_path / "out", _contract(tmp_path))

    imported = built.imported(built.adapter)
    assert ("datetime", "date") in imported
    assert ("ms_demo.domain.model.book.book", "Book") in imported


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_only_the_adapter_and_its_test_change(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    base = _build(factory_cls(), tmp_path / "base", GatewayContract())
    stubbed = _build(factory_cls(), tmp_path / "stubbed", _contract(tmp_path))

    assert stubbed.files.keys() == base.files.keys()
    changed = {path for path, text in stubbed.files.items() if text != base.files[path]}
    assert changed == {stubbed.adapter, stubbed.test}


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_the_adapter_test_has_one_test_per_stub(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    built = _build(factory_cls(), tmp_path / "out", _contract(tmp_path))

    test = built.files[built.test]
    assert "async def test_find_by_id_raises_not_implemented(" in test
    assert "\ndef test_count_raises_not_implemented(" in test
    assert "async def test_find_published_between_dates_for_a_long_report_raises_not_implemented(" in test


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_stub_tests_with_arguments_import_any(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    built = _build(factory_cls(), tmp_path / "out", _contract(tmp_path))

    assert ("unittest.mock", "ANY") in built.imported(built.test)


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_stub_tests_without_arguments_do_not_import_any(
    factory_cls: type[DrivenAdapterFactory], tmp_path: Path
) -> None:
    contract = _contract(tmp_path)
    only_count = replace(contract, methods=tuple(m for m in contract.methods if m.name == "count"))

    built = _build(factory_cls(), tmp_path / "out", only_count)

    assert ("unittest.mock", "ANY") not in built.imported(built.test)


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_a_gateway_method_named_like_a_helper_gets_no_stub(
    factory_cls: type[DrivenAdapterFactory],
    tmp_path: Path,
) -> None:
    helper = sorted(factory_cls.helper_methods - {"__init__"})[0]
    extra = f"\n    @abstractmethod\n    async def {helper}(self) -> None: ...\n"
    base = _build(factory_cls(), tmp_path / "base", GatewayContract())

    built = _build(factory_cls(), tmp_path / "out", _contract(tmp_path, extra))

    assert built.files[built.adapter].count(f"def {helper}(") == base.files[base.adapter].count(f"def {helper}(")
    # The secrets template has its own test of this name, for its get_secret helper.
    stub_test = f"def test_{helper}_raises_not_implemented("
    assert built.files[built.test].count(stub_test) == base.files[base.test].count(stub_test)


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_an_empty_contract_builds_what_no_contract_builds(
    factory_cls: type[DrivenAdapterFactory],
    tmp_path: Path,
) -> None:
    empty = _build(factory_cls(), tmp_path / "empty", GatewayContract())
    absent = _build(factory_cls(), tmp_path / "absent", None)

    assert empty.files == absent.files


@pytest.mark.parametrize("factory_cls", _FACTORIES, ids=_IDS)
def test_the_stubbed_files_are_valid_python(factory_cls: type[DrivenAdapterFactory], tmp_path: Path) -> None:
    built = _build(factory_cls(), tmp_path / "out", _contract(tmp_path))

    for path in (built.adapter, built.test):
        ast.parse(built.files[path])


@pytest.mark.parametrize("type_name", sorted(DRIVEN_ADAPTER_FACTORIES))
def test_every_adapter_type_names_the_templates_that_render_its_stubs(type_name: str, tmp_path: Path) -> None:
    factory = DRIVEN_ADAPTER_FACTORIES[type_name]()
    project = ProjectContext(name="ms-demo")
    module = ModuleContext(name=factory.module_name("book") or "book", project=project)
    builder = ModuleBuilder(project_root=tmp_path, project_ctx=project, module_ctx=module, dry_run=True)

    assert factory.adapter_template in {tpl for _, tpl in type(factory).src_files}
    assert factory.adapter_test_template in {tpl for _, tpl in factory.test_file_specs(builder)}


class _GenericWithTwoTestFiles(DrivenAdapterGeneric):
    @override
    def test_file_specs(self, builder: ModuleBuilder) -> tuple[FileSpec, ...]:
        return (*super().test_file_specs(builder), ("test_extra.py", "__init__.py.jinja2"))


def test_only_the_stub_test_file_gets_the_stub_test_imports(tmp_path: Path) -> None:
    base = _build(_GenericWithTwoTestFiles(), tmp_path / "base", GatewayContract())
    built = _build(_GenericWithTwoTestFiles(), tmp_path / "out", _contract(tmp_path))

    extra = built.test.with_name("test_extra.py")
    assert built.files[extra] == base.files[extra]
