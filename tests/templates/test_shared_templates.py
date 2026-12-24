"""Template rendering tests for the _shared/ group (gateway stub macros)."""

from __future__ import annotations

import ast

from scaffold_ca_python.core.gateway_contract import GatewayMethod, GatewayParam
from scaffold_ca_python.core.gateway_stubs import stub_methods, stub_tests
from tests.helpers import renderer

_SELF = GatewayParam(text="self", name="self", kind="positional", required=True)
_KEY = GatewayParam(text="key: int", name="key", kind="positional", required=True)
_LONG = tuple(
    GatewayParam(text=f"argument_number_{i}: str", name=f"argument_number_{i}", kind="positional", required=True)
    for i in range(6)
)

_METHODS = [
    GatewayMethod(name="find", is_async=True, decorators=(), params=(_SELF, _KEY), returns="int | None"),
    GatewayMethod(name="count", is_async=False, decorators=(), params=(_SELF,), returns="int"),
    GatewayMethod(name="label", is_async=False, decorators=("property",), params=(_SELF,), returns="str"),
    GatewayMethod(name="store_everything", is_async=True, decorators=(), params=(_SELF, *_LONG), returns=None),
]

_ADAPTER = (
    '{% from "_shared/gateway_stubs.jinja2" import method_stubs %}'
    "class Adapter:\n"
    "    def ping(self) -> bool:\n"
    "        return True{{ method_stubs(stubs, comments) }}\n"
)
_TESTS = (
    '{% from "_shared/gateway_stubs.jinja2" import stub_tests %}'
    "import pytest\n"
    "from unittest.mock import ANY\n"
    "{{ stub_tests(tests, fixture, target) }}\n"
)


def _render_adapter(comments: list[str]) -> str:
    return renderer.render_string(_ADAPTER, {"stubs": stub_methods(_METHODS), "comments": comments})


def test_method_stubs_render_valid_python_with_every_stub() -> None:
    out = _render_adapter([])
    names = [n.name for n in ast.walk(ast.parse(out)) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
    assert names == ["ping", "find", "count", "label", "store_everything"]


def test_method_stubs_keep_async_and_decorators() -> None:
    out = _render_adapter([])
    assert "    async def find(self, key: int) -> int | None:\n        raise NotImplementedError\n" in out
    assert "    @property\n    def label(self) -> str:\n        raise NotImplementedError\n" in out


def test_method_stubs_wrap_long_signatures_one_parameter_per_line() -> None:
    out = _render_adapter([])
    assert "    async def store_everything(\n        self,\n        argument_number_0: str,\n" in out
    assert "        argument_number_5: str,\n    ):\n        raise NotImplementedError" in out


def test_method_stubs_put_comments_only_in_async_stubs() -> None:
    out = _render_adapter(["async with pool.connection() as conn:"])
    assert "    async def find(self, key: int) -> int | None:\n        # async with pool.connection() as conn:\n" in out
    assert "    def count(self) -> int:\n        raise NotImplementedError\n" in out


def test_method_stubs_render_nothing_without_methods() -> None:
    out = renderer.render_string(_ADAPTER, {"stubs": [], "comments": []})
    assert out == "class Adapter:\n    def ping(self) -> bool:\n        return True\n"


def test_stub_tests_render_one_test_per_method() -> None:
    context = {
        "tests": stub_tests(_METHODS, fixture="adapter: Adapter", target="adapter"),
        "fixture": "adapter: Adapter",
        "target": "adapter",
    }
    out = renderer.render_string(_TESTS, context)
    tree = ast.parse(out)
    names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
    assert names == [
        "test_find_raises_not_implemented",
        "test_count_raises_not_implemented",
        "test_label_raises_not_implemented",
        "test_store_everything_raises_not_implemented",
    ]
    assert "async def test_find_raises_not_implemented(adapter: Adapter) -> None:\n" in out
    assert "        await adapter.find(ANY)\n" in out
    assert "        _ = adapter.label\n" in out


def test_method_stubs_keep_type_parameters() -> None:
    method = GatewayMethod(
        name="convert", is_async=False, decorators=(), params=(_SELF, _KEY), returns="T", type_params="[T]"
    )
    out = renderer.render_string(_ADAPTER, {"stubs": stub_methods([method]), "comments": []})
    assert "    def convert[T](self, key: int) -> T:\n        raise NotImplementedError\n" in out
