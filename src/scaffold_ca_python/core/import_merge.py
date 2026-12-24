"""Add imports to the import block of a rendered module, in the order ruff's isort rules expect.

Generated files must pass ``ruff check`` (rule ``I``) before the CLI formats them, so a template that
needs imports known only at generation time (the names a gateway's signatures use) cannot just append
them. The statements already in the block keep their text and position; each new statement goes to its
section and to the place ruff would put it.
"""

from __future__ import annotations

import ast
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field

from scaffold_ca_python.core.errors import ScaffoldError
from scaffold_ca_python.core.gateway_contract import ImportSpec

LINE_LENGTH = 120
"""``line-length`` of the generated projects' ruff config."""

_SECTIONS = ("future", "stdlib", "third_party", "first_party", "local_folder")
"""ruff's isort sections, in order; ``local_folder`` holds relative imports."""


class ImportClashError(ScaffoldError):
    """A new import binds a name that the module already binds to something else."""


class ImportBlockError(ScaffoldError):
    """The module's import block can't take new imports without losing or breaking part of it."""


@dataclass
class _Statement:
    section: str
    straight: bool
    module: str
    members: list[ImportSpec] = field(default_factory=list)
    text: str = ""
    wrapped: bool = False
    changed: bool = False
    line: int = 0


def add_imports(source: str, imports: Iterable[ImportSpec], first_party: str) -> str:
    """Return *source* with *imports* added to its leading import block.

    Imports the block already has are skipped, and with nothing to add *source* is returned as it is.
    Raises ``ImportClashError`` when a new import binds a name the block already binds to something else,
    and ``ImportBlockError`` when the block can't be rewritten without loss: there is no block, the module
    is not valid Python, a comment sits between its statements or on a statement a name must join, or a
    line holds two statements.
    """
    wanted = list(imports)
    if not wanted:
        return source
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        msg = f"The rendered module is not valid Python (line {exc.lineno}), so no import can be added to it."
        raise ImportBlockError(msg) from exc
    block = _leading_imports(tree)
    if not block:
        msg = "The rendered module has no import block to add imports to."
        raise ImportBlockError(msg)
    lines = source.splitlines(keepends=True)
    _check_block(block, lines)
    statements = [_statement(node, lines, first_party) for node in block]
    present = {spec for stmt in statements for spec in stmt.members}
    bound = {spec.bound_name: spec for spec in present}

    for spec in wanted:
        if spec in present:
            continue
        existing = bound.get(spec.bound_name)
        if existing is not None and not (existing.is_plain_module and spec.is_plain_module):
            msg = (
                f"Cannot import '{spec.bound_name}' from '{spec.module}': the generated file already "
                f"imports it from '{existing.module}'."
            )
            raise ImportClashError(msg)
        present.add(spec)
        bound[spec.bound_name] = spec
        _insert(statements, spec, first_party)

    start = block[0].lineno - 1
    end = block[-1].end_lineno or block[-1].lineno
    sections = [
        "\n".join(_text(stmt) for stmt in statements if stmt.section == section)
        for section in _SECTIONS
        if any(stmt.section == section for stmt in statements)
    ]
    return "".join(lines[:start]) + "\n\n".join(sections) + "\n" + "".join(lines[end:])


def _leading_imports(tree: ast.Module) -> list[ast.Import | ast.ImportFrom]:
    body = tree.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    block: list[ast.Import | ast.ImportFrom] = []
    for node in body:
        if not isinstance(node, ast.Import | ast.ImportFrom):
            break
        block.append(node)
    return block


def _check_block(block: list[ast.Import | ast.ImportFrom], lines: list[str]) -> None:
    """Reject a block whose rewrite would drop text: the block is rebuilt from its statements' own lines."""
    covered: set[int] = set()
    for node in block:
        if node.lineno in covered:
            msg = f"Line {node.lineno} of the rendered module holds more than one import statement."
            raise ImportBlockError(msg)
        covered.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    for number in range(block[0].lineno, max(covered) + 1):
        if number not in covered and lines[number - 1].strip():
            msg = (
                f"Line {number} of the rendered module is a comment inside its import block, "
                "which adding imports would drop."
            )
            raise ImportBlockError(msg)


def _statement(node: ast.Import | ast.ImportFrom, lines: list[str], first_party: str) -> _Statement:
    text = "".join(lines[node.lineno - 1 : node.end_lineno]).rstrip("\n")
    if isinstance(node, ast.Import):
        module = node.names[0].name
        members = [ImportSpec(module=alias.name, asname=alias.asname) for alias in node.names]
        return _Statement(_section(module, first_party), True, module, members, text, line=node.lineno)
    module = "." * node.level + (node.module or "")
    members = [ImportSpec(module=module, name=alias.name, asname=alias.asname) for alias in node.names]
    section = _section(module, first_party)
    return _Statement(section, False, module, members, text, wrapped="(" in text, line=node.lineno)


def _join(stmt: _Statement, spec: ImportSpec) -> None:
    """Add *spec* to the from-import *stmt*, which is then rewritten from its members."""
    if "#" in stmt.text:
        msg = (
            f"Line {stmt.line} of the rendered module has a comment on the import statement that "
            f"'{spec.bound_name}' joins, which rewriting the statement would drop."
        )
        raise ImportBlockError(msg)
    if ";" in stmt.text:
        msg = f"Line {stmt.line} of the rendered module holds more than one statement."
        raise ImportBlockError(msg)
    stmt.members.append(spec)
    stmt.changed = True


def _section(module: str, first_party: str) -> str:
    root = module.split(".", 1)[0]
    if root == "__future__":
        return "future"
    if module.startswith("."):
        return "local_folder"
    if root == first_party:
        return "first_party"
    if root in sys.stdlib_module_names:
        return "stdlib"
    return "third_party"


def _insert(statements: list[_Statement], spec: ImportSpec, first_party: str) -> None:
    if spec.name is not None and spec.asname is None:
        for stmt in statements:
            if not stmt.straight and stmt.module == spec.module and all(m.asname is None for m in stmt.members):
                _join(stmt, spec)
                return
    new = _Statement(_section(spec.module, first_party), spec.name is None, spec.module, [spec], changed=True)
    key = _statement_key(new)
    position = len(statements)
    for index, stmt in enumerate(statements):
        if stmt.section == new.section and _statement_key(stmt) > key:
            position = index
            break
        if _SECTIONS.index(stmt.section) > _SECTIONS.index(new.section):
            position = index
            break
    statements.insert(position, new)


def _text(stmt: _Statement) -> str:
    if not stmt.changed:
        return stmt.text
    if stmt.straight:
        spec = stmt.members[0]
        return f"import {spec.module}" + (f" as {spec.asname}" if spec.asname else "")
    members = [_member_text(m) for m in sorted(stmt.members, key=_member_key)]
    inline = f"from {stmt.module} import {', '.join(members)}"
    if not stmt.wrapped and len(inline) <= LINE_LENGTH:
        return inline
    body = "".join(f"    {member},\n" for member in members)
    return f"from {stmt.module} import (\n{body})"


def _member_text(spec: ImportSpec) -> str:
    return f"{spec.name} as {spec.asname}" if spec.asname else str(spec.name)


def _natural(text: str) -> tuple[tuple[int, int | str], ...]:
    return tuple((0, int(part)) if part.isdigit() else (1, part) for part in re.split(r"(\d+)", text) if part)


def _statement_key(stmt: _Statement) -> tuple[object, ...]:
    first = sorted(stmt.members, key=_member_key)[0]
    return (not stmt.straight, _natural(stmt.module.lower()), stmt.module, _member_key(first))


def _member_key(spec: ImportSpec) -> tuple[object, ...]:
    name = spec.name or spec.module
    if len(name) > 1 and name.isupper():
        kind = 0
    elif name[:1].isupper():
        kind = 1
    else:
        kind = 2
    return (kind, _natural(name.lower()), name, spec.asname or "")
