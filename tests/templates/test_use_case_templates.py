"""Template rendering tests for use_case/ group."""

import ast
from pathlib import Path

import pytest

from scaffold_ca_python.core.gateway_stubs import stub_methods
from scaffold_ca_python.core.name_utils import to_pascal_case
from scaffold_ca_python.models.context import ModuleContext, ProjectContext
from tests.gateway_sources import STUB_SIGNATURES, read_contract
from tests.helpers import read_template as _tmpl
from tests.helpers import renderer


def _project() -> ProjectContext:
    return ProjectContext(name="my-app")


def _ctx() -> ModuleContext:
    return ModuleContext(name="create-order", project=_project())


def test_use_case_class_name_present() -> None:
    out = renderer.render_string(_tmpl("use_case/use_case.py.jinja2"), _ctx().model_dump())
    assert "CreateOrder" in out


def test_use_case_has_async_execute() -> None:
    out = renderer.render_string(_tmpl("use_case/use_case.py.jinja2"), _ctx().model_dump())
    assert "async def execute" in out


def test_use_case_class_has_use_case_suffix() -> None:
    out = renderer.render_string(_tmpl("use_case/use_case.py.jinja2"), _ctx().model_dump())
    assert "CreateOrderUseCase" in out


def test_test_use_case_imports_class() -> None:
    out = renderer.render_string(_tmpl("use_case/test_use_case.py.jinja2"), _ctx().model_dump())
    assert "CreateOrderUseCase" in out


def test_test_use_case_has_async_test() -> None:
    out = renderer.render_string(_tmpl("use_case/test_use_case.py.jinja2"), _ctx().model_dump())
    assert "async def test_" in out


def test_test_use_case_imports_from_usecase_suffixed_module() -> None:
    out = renderer.render_string(_tmpl("use_case/test_use_case.py.jinja2"), _ctx().model_dump())
    assert "from my_app.domain.usecase.create_order_usecase import CreateOrderUseCase" in out


def test_rendered_templates_are_valid_python() -> None:
    for name in ("use_case/use_case.py.jinja2", "use_case/test_use_case.py.jinja2"):
        ast.parse(renderer.render_string(_tmpl(name), _ctx().model_dump()))


# fakes of gateways that declare abstract methods

_FAKE_TEMPLATES = ["use_case/test_use_case.py.jinja2", "use_case/test_use_case_factory.py.jinja2"]


def _gateway(name: str, model: str, stubs: list[dict[str, object]] | None) -> dict[str, object]:
    gateway: dict[str, object] = {"name": name, "class_name": to_pascal_case(name), "model_module": model}
    if stubs is not None:
        gateway["stubs"] = stubs
    return gateway


def _render_fakes(template: str, stubs: list[dict[str, object]] | None) -> str:
    ctx = _ctx().model_dump()
    ctx["gateways"] = [_gateway("book_repository", "book", stubs), _gateway("order_repository", "order", stubs)]
    return renderer.render_string(_tmpl(template), ctx)


@pytest.mark.parametrize("template", _FAKE_TEMPLATES)
def test_each_fake_implements_the_methods_of_its_gateway(template: str, tmp_path: Path) -> None:
    out = _render_fakes(template, stub_methods(read_contract(tmp_path, pkg="my_app").methods))
    for signature in STUB_SIGNATURES:
        assert out.count(signature) == 2


@pytest.mark.parametrize("template", _FAKE_TEMPLATES)
def test_each_gateway_gets_its_own_fake(template: str, tmp_path: Path) -> None:
    out = _render_fakes(template, stub_methods(read_contract(tmp_path, pkg="my_app").methods))
    assert "class _FakeBookRepository(BookRepository):" in out
    assert "class _FakeOrderRepository(OrderRepository):" in out


@pytest.mark.parametrize("template", _FAKE_TEMPLATES)
def test_fakes_with_stubs_are_valid_python(template: str, tmp_path: Path) -> None:
    ast.parse(_render_fakes(template, stub_methods(read_contract(tmp_path, pkg="my_app").methods)))


@pytest.mark.parametrize("template", _FAKE_TEMPLATES)
def test_fakes_of_empty_gateways_render_as_without_stub_data(template: str) -> None:
    assert _render_fakes(template, []) == _render_fakes(template, None)


@pytest.mark.parametrize("template", _FAKE_TEMPLATES)
def test_fakes_get_no_access_comments(template: str, tmp_path: Path) -> None:
    out = _render_fakes(template, stub_methods(read_contract(tmp_path, pkg="my_app").methods))
    assert out.count("        # ") == _render_fakes(template, []).count("        # ")
