"""Template data for the stubs of a gateway's abstract methods (see templates/_shared/gateway_stubs.jinja2).

Each signature is kept on one line when it fits the generated projects' line length; otherwise it gets one
parameter per line and a trailing comma, which ``ruff format`` keeps as is.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

from scaffold_ca_python.core.gateway_contract import GatewayMethod
from scaffold_ca_python.core.import_merge import LINE_LENGTH

_METHOD_INDENT = 4
_CALL_INDENT = 8


def stub_methods(methods: Sequence[GatewayMethod], *, skip: Collection[str] = ()) -> list[dict[str, object]]:
    """Return one entry per method to stub, leaving out the names in *skip* (methods the class already has)."""
    entries: list[dict[str, object]] = []
    for method in methods:
        if method.name in skip:
            continue
        params = [p.text for p in method.params]
        prefix = "async def " if method.is_async else "def "
        returns = f" -> {method.returns}" if method.returns else ""
        line = f"{' ' * _METHOD_INDENT}{prefix}{method.name}{method.type_params}({', '.join(params)}){returns}:"
        entries.append(
            {
                "name": method.name,
                "is_async": method.is_async,
                "decorators": list(method.decorators),
                "type_params": method.type_params,
                "params": params,
                "returns": method.returns,
                "wrap": len(line) > LINE_LENGTH and bool(params),
            }
        )
    return entries


def stub_tests(
    methods: Sequence[GatewayMethod],
    *,
    fixture: str,
    target: str,
    skip: Collection[str] = (),
) -> list[dict[str, object]]:
    """Return one test entry per stubbed method; setters and deleters share the test of their property.

    *fixture* is the test function's parameter (may be empty) and *target* the expression the test calls.
    """
    entries: list[dict[str, object]] = []
    seen: set[str] = set()
    for method in methods:
        if method.name in skip or method.name in seen or method.access == "accessor":
            continue
        seen.add(method.name)
        args = list(method.call_args())
        prefix = "async def " if method.is_async else "def "
        definition = f"{prefix}test_{method.name}_raises_not_implemented({fixture}) -> None:"
        awaited = "await " if method.is_async else ""
        call = f"{' ' * _CALL_INDENT}{awaited}{target}.{method.name}({', '.join(args)})"
        entries.append(
            {
                "name": method.name,
                "is_async": method.is_async and method.access == "call",
                "access": method.access,
                "args": args,
                "wrap_def": len(definition) > LINE_LENGTH and bool(fixture),
                "wrap_call": len(call) > LINE_LENGTH and bool(args),
            }
        )
    return entries
