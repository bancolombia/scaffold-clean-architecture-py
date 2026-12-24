"""Tests for the template data of gateway stubs."""

from __future__ import annotations

from dataclasses import replace

from scaffold_ca_python.core.gateway_contract import GatewayMethod, GatewayParam
from scaffold_ca_python.core.gateway_stubs import stub_methods, stub_tests
from scaffold_ca_python.core.import_merge import LINE_LENGTH

_SELF = GatewayParam(text="self", name="self", kind="positional", required=True)


def _method(
    name: str,
    *params: GatewayParam,
    returns: str | None = "None",
    is_async: bool = False,
    decorators: tuple[str, ...] = (),
) -> GatewayMethod:
    return GatewayMethod(
        name=name,
        is_async=is_async,
        decorators=decorators,
        params=(_SELF, *params),
        returns=returns,
    )


def _param_of_length(length: str | int) -> GatewayParam:
    text = f"v: {'x' * (int(length) - 3)}"
    return GatewayParam(text=text, name="v", kind="positional", required=True)


def _signature_length(name: str, param: GatewayParam) -> int:
    return len(f"    def {name}(self, {param.text}) -> None:")


def test_signature_that_fits_exactly_stays_on_one_line() -> None:
    base = _signature_length("m", _param_of_length(3))
    param = _param_of_length(3 + LINE_LENGTH - base)
    assert _signature_length("m", param) == LINE_LENGTH
    assert stub_methods([_method("m", param)])[0]["wrap"] is False


def test_signature_one_column_too_long_is_wrapped() -> None:
    base = _signature_length("m", _param_of_length(3))
    param = _param_of_length(4 + LINE_LENGTH - base)
    assert _signature_length("m", param) == LINE_LENGTH + 1
    assert stub_methods([_method("m", param)])[0]["wrap"] is True


def test_async_prefix_counts_toward_the_length() -> None:
    base = _signature_length("m", _param_of_length(3))
    param = _param_of_length(3 + LINE_LENGTH - base)
    assert stub_methods([_method("m", param, is_async=True)])[0]["wrap"] is True


def test_skipped_names_get_no_stub_and_no_test() -> None:
    methods = [_method("ping"), _method("find")]
    assert [m["name"] for m in stub_methods(methods, skip={"ping"})] == ["find"]
    assert [t["name"] for t in stub_tests(methods, fixture="", target="x", skip={"ping"})] == ["find"]


def test_stub_keeps_decorators_and_return_annotation() -> None:
    (entry,) = stub_methods([_method("size", returns="int", decorators=("property",))])
    assert entry["decorators"] == ["property"]
    assert entry["returns"] == "int"
    assert entry["params"] == ["self"]


def test_property_test_reads_the_attribute_and_setter_shares_it() -> None:
    getter = _method("size", returns="int", decorators=("property",))
    setter = _method("size", GatewayParam(text="value: int", name="value", kind="positional", required=True))
    setter = GatewayMethod(name="size", is_async=False, decorators=("size.setter",), params=setter.params, returns=None)
    tests = stub_tests([getter, setter], fixture="adapter: A", target="adapter")
    assert len(tests) == 1
    assert tests[0]["access"] == "property"
    assert tests[0]["is_async"] is False


def test_call_arguments_cover_required_parameters_only() -> None:
    method = GatewayMethod(
        name="find",
        is_async=True,
        decorators=(),
        params=(
            _SELF,
            GatewayParam(text="key: int", name="key", kind="positional", required=True),
            GatewayParam(text="/"),
            GatewayParam(text="title: str = 'x'", name="title", kind="positional"),
            GatewayParam(text="*args: str", name="args", kind="var_positional"),
            GatewayParam(text="limit: int", name="limit", kind="keyword", required=True),
            GatewayParam(text="page: int = 1", name="page", kind="keyword"),
            GatewayParam(text="**kw: object", name="kw", kind="var_keyword"),
        ),
        returns="None",
    )
    (test,) = stub_tests([method], fixture="", target="Repo(MagicMock())")
    assert test["args"] == ["ANY", "limit=ANY"]
    assert test["is_async"] is True
    assert test["wrap_call"] is False


def test_staticmethod_keeps_its_first_parameter() -> None:
    method = GatewayMethod(
        name="check",
        is_async=False,
        decorators=("staticmethod",),
        params=(GatewayParam(text="value: str", name="value", kind="positional", required=True),),
        returns="bool",
    )
    assert stub_tests([method], fixture="", target="x")[0]["args"] == ["ANY"]


def test_long_call_and_definition_are_wrapped() -> None:
    params = tuple(
        GatewayParam(text=f"value_number_{i}: int", name=f"value_number_{i}", kind="keyword", required=True)
        for i in range(8)
    )
    long_name = "find_" + "n" * 100
    (test,) = stub_tests([_method(long_name, *params)], fixture="adapter: SomeAdapter", target="adapter")
    assert test["wrap_call"] is True
    assert test["wrap_def"] is True


def test_abstract_setter_of_a_concrete_property_gets_a_stub_but_no_test() -> None:
    value = GatewayParam(text="value: int", name="value", kind="positional", required=True)
    setter = GatewayMethod(
        name="size", is_async=False, decorators=("size.setter",), params=(_SELF, value), returns=None
    )
    assert [m["name"] for m in stub_methods([setter])] == ["size"]
    assert stub_tests([setter], fixture="adapter: A", target="adapter") == []


def _test_definition_length(name: str, fixture: str) -> int:
    return len(f"def test_{name}_raises_not_implemented({fixture}) -> None:")


def test_test_definition_wraps_only_past_the_line_length() -> None:
    fixture = "adapter: SomeAdapter"
    fits = "n" * (1 + LINE_LENGTH - _test_definition_length("n", fixture))
    assert _test_definition_length(fits, fixture) == LINE_LENGTH
    assert stub_tests([_method(fits)], fixture=fixture, target="adapter")[0]["wrap_def"] is False
    assert stub_tests([_method(fits + "n")], fixture=fixture, target="adapter")[0]["wrap_def"] is True


def test_test_call_wraps_only_past_the_line_length() -> None:
    key = GatewayParam(text="key: int", name="key", kind="positional", required=True)
    indent = 8
    fits = "n" * (LINE_LENGTH - len(" " * indent + "adapter.(ANY)"))
    assert len(f"{' ' * indent}adapter.{fits}(ANY)") == LINE_LENGTH
    assert stub_tests([_method(fits, key)], fixture="", target="adapter")[0]["wrap_call"] is False
    assert stub_tests([_method(fits + "n", key)], fixture="", target="adapter")[0]["wrap_call"] is True


def test_definition_without_fixture_is_never_wrapped() -> None:
    (test,) = stub_tests([_method("find_" + "n" * 120)], fixture="", target="x")
    assert test["wrap_def"] is False


def test_type_parameters_are_kept_and_count_toward_the_length() -> None:
    base = _signature_length("m", _param_of_length(3))
    param = _param_of_length(3 + LINE_LENGTH - base - len("[T]"))
    fits, too_long = (
        replace(_method("m", p), type_params="[T]") for p in (param, _param_of_length(len(param.text) + 1))
    )
    assert [m["wrap"] for m in stub_methods([fits, too_long])] == [False, True]
    assert stub_methods([fits])[0]["type_params"] == "[T]"
