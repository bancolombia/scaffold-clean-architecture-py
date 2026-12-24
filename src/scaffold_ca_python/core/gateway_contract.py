"""Read the abstract methods of a domain gateway, so generators can stub them."""

from __future__ import annotations

import ast
import builtins
import copy
import tokenize
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import override

from scaffold_ca_python.core.errors import ScaffoldError

_BUILTIN_NAMES = frozenset(dir(builtins))
_NEUTRAL_BASES = frozenset({"ABC", "abc.ABC", "Generic", "typing.Generic", "Protocol", "typing.Protocol"})


@dataclass(frozen=True, order=True)
class ImportSpec:
    """One imported name: ``from module import name as asname``, or ``import module as asname`` when name is None."""

    module: str
    name: str | None = None
    asname: str | None = None

    @property
    def is_plain_module(self) -> bool:
        """``import a.b`` with no alias: several of them bind the same top package (``a``) without clashing."""
        return self.name is None and self.asname is None

    @property
    def bound_name(self) -> str:
        """Name the import binds in the importing module."""
        if self.asname:
            return self.asname
        if self.name is not None:
            return self.name
        return self.module.split(".", 1)[0]


@dataclass(frozen=True)
class GatewayParam:
    """One parameter of a gateway method, or a ``/`` or ``*`` marker."""

    text: str
    """Source text, e.g. ``item_id: int`` or ``*``."""
    name: str | None = None
    kind: str = "marker"
    """``positional``, ``keyword``, ``var_positional``, ``var_keyword`` or ``marker``."""
    required: bool = False


@dataclass(frozen=True)
class GatewayMethod:
    """An abstract method of the gateway, with its signature as written in the gateway module."""

    name: str
    is_async: bool
    decorators: tuple[str, ...]
    params: tuple[GatewayParam, ...]
    returns: str | None
    names: tuple[str, ...] = ()
    """Names its decorators, annotations and defaults use, in order (``datetime`` for ``datetime.date``)."""
    type_params: str = ""
    """Type parameters of a generic method, with their brackets (``[T]``)."""

    @property
    def access(self) -> str:
        """``property`` for a property getter, ``accessor`` for a setter or deleter, else ``call``."""
        if "property" in self.decorators:
            return "property"
        if any(d.endswith((".setter", ".deleter")) for d in self.decorators):
            return "accessor"
        return "call"

    @property
    def is_static(self) -> bool:
        return "staticmethod" in self.decorators

    def call_args(self) -> tuple[str, ...]:
        """Placeholder arguments that satisfy every required parameter, e.g. ``ANY`` or ``name=ANY``."""
        params = [p for p in self.params if p.kind != "marker"]
        if not self.is_static and params and params[0].kind == "positional":
            params = params[1:]
        args: list[str] = []
        for param in params:
            if not param.required:
                continue
            args.append("ANY" if param.kind == "positional" else f"{param.name}=ANY")
        return tuple(args)


@dataclass(frozen=True)
class GatewayContract:
    """What a generator needs to implement a gateway: its abstract methods and the imports their signatures use."""

    methods: tuple[GatewayMethod, ...] = ()
    imports: tuple[ImportSpec, ...] = ()
    unresolved_names: tuple[str, ...] = ()
    """Names used in a signature that are neither imported, defined in the gateway module, nor builtins."""
    other_bases: tuple[str, ...] = ()
    """Base classes other than ABC, Generic and Protocol: their abstract methods are not read."""
    missing_class: bool = False
    """The gateway module neither defines nor imports the class, so importing it from there fails."""

    def imports_for(self, methods: Iterable[GatewayMethod]) -> tuple[ImportSpec, ...]:
        """The imports that the signatures of *methods* need, so a skipped method adds no unused import."""
        names = {name for method in methods for name in method.names}
        return tuple(spec for spec in self.imports if spec.bound_name in names)


@dataclass
class _ModuleScope:
    imports: dict[str, list[ImportSpec]] = field(default_factory=dict)
    defined: set[str] = field(default_factory=set)
    abstract_names: set[str] = field(default_factory=lambda: {"abstractmethod"})
    abc_modules: set[str] = field(default_factory=set)
    star_import: bool = False


@dataclass(frozen=True)
class _ClassBody:
    """Where a signature is read from: the module's source and imports, and the names the gateway class defines."""

    source: str
    imports: Mapping[str, list[ImportSpec]]
    class_name: str
    members: Mapping[str, ast.expr | None]
    """A private constant has its value here, because no other class can read its name; the rest have ``None``."""


def read_gateway_contract(path: Path, class_name: str, module: str) -> GatewayContract:
    """Read the abstract methods of *class_name* in the gateway file *path*.

    *module* is the dotted name of the gateway module; relative imports are resolved against it.
    Returns a contract without methods when the class is not found. Raises ``ScaffoldError`` when the file
    cannot be read, is not valid Python, or nests an expression deeper than Python's parser and
    ``ast.unparse`` can follow.
    """
    source, tree = _parse(path)
    try:
        return _read_contract(tree, source, class_name, module)
    except RecursionError as exc:
        raise ScaffoldError(_too_deep(path)) from exc


def _too_deep(path: Path) -> str:
    return f"Gateway file '{path.name}' has an expression nested too deeply to read."


def _read_contract(tree: ast.Module, source: str, class_name: str, module: str) -> GatewayContract:
    gateway_class = next(
        (node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name),
        None,
    )
    scope = _ModuleScope()
    _collect_scope(tree.body, scope, module)
    if gateway_class is None:
        bound = scope.star_import or class_name in scope.imports or class_name in scope.defined
        return GatewayContract(missing_class=not bound)

    body = _ClassBody(source, scope.imports, class_name, _class_members(gateway_class))
    methods = [
        _method(node, abstract, body)
        for node in gateway_class.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and (abstract := [d for d in node.decorator_list if _is_abstract(d, scope)])
    ]
    imports, unresolved = _resolve([name for method in methods for name in method.names], scope, module)
    other_bases = tuple(
        text
        for base in gateway_class.bases
        if (text := ast.unparse(base)) not in _NEUTRAL_BASES and not _is_generic(base)
    )
    return GatewayContract(
        methods=tuple(methods),
        imports=imports,
        unresolved_names=unresolved,
        other_bases=other_bases,
    )


def _decode(path: Path) -> str:
    """Read the file in the encoding Python would use: UTF-8, unless a byte order mark or a coding comment says so."""
    try:
        with tokenize.open(path) as file:
            return file.read()
    except OSError as exc:
        raise ScaffoldError(f"Cannot read gateway file '{path.name}': {type(exc).__name__}.") from exc
    except (SyntaxError, UnicodeDecodeError) as exc:
        msg = f"Cannot decode gateway file '{path.name}': it is not UTF-8, or not in the encoding it declares."
        raise ScaffoldError(msg) from exc


def _parse(path: Path) -> tuple[str, ast.Module]:
    source = _decode(path)
    try:
        return source, ast.parse(source, filename=path.name)
    except SyntaxError as exc:
        where = f" (line {exc.lineno})" if exc.lineno else ""
        raise ScaffoldError(f"Gateway file '{path.name}' is not valid Python{where}.") from exc
    except RecursionError as exc:
        raise ScaffoldError(_too_deep(path)) from exc


def _method(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    abstract: list[ast.expr],
    body: _ClassBody,
) -> GatewayMethod:
    used: list[str] = []
    decorators = tuple(_value(d, body, used) for d in node.decorator_list if d not in abstract)
    type_params = ", ".join(_annotation(p, body, used) for p in node.type_params)
    own = {
        param.name for param in node.type_params if isinstance(param, ast.TypeVar | ast.TypeVarTuple | ast.ParamSpec)
    }
    params = tuple(_params(node.args, body, used))
    returns = _annotation(node.returns, body, used) if node.returns is not None else None
    return GatewayMethod(
        name=node.name,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        decorators=decorators,
        params=params,
        returns=returns,
        names=tuple(name for name in dict.fromkeys(used) if name not in own),
        type_params=f"[{type_params}]" if type_params else "",
    )


def _resolve(used: list[str], scope: _ModuleScope, module: str) -> tuple[tuple[ImportSpec, ...], tuple[str, ...]]:
    """Map each used name to the imports it needs; return those imports and the names with no known source."""
    imports: list[ImportSpec] = []
    unresolved: list[str] = []
    for name in dict.fromkeys(used):
        if name in scope.imports:
            imports.extend(_needed(scope.imports[name]))
        elif name in scope.defined:
            imports.append(ImportSpec(module=module, name=name))
        elif name not in _BUILTIN_NAMES:
            unresolved.append(name)
    return tuple(dict.fromkeys(imports)), tuple(unresolved)


def _needed(specs: list[ImportSpec]) -> list[ImportSpec]:
    """The imports of one bound name that a generated file needs.

    Plain ``import a.b`` and ``import a.c`` are all needed (for ``a.b.X`` and ``a.c.Y``). Any other repeat is
    an alternative, from ``try``/``except ImportError`` or a ``TYPE_CHECKING`` branch: the first one is enough.
    """
    if specs[0].is_plain_module:
        return [spec for spec in specs if spec.is_plain_module]
    return specs[:1]


def _collect_scope(body: list[ast.stmt], scope: _ModuleScope, module: str) -> None:
    """Record module-level imports and definitions, also inside top-level ``if`` and ``try`` blocks."""
    for node in body:
        if isinstance(node, ast.Import):
            _record_import(node, scope)
        elif isinstance(node, ast.ImportFrom):
            _record_import_from(node, scope, module)
        else:
            scope.defined.update(_defined_names(node))
            for nested in _nested_bodies(node):
                _collect_scope(nested, scope, module)


def _record_import(node: ast.Import, scope: _ModuleScope) -> None:
    for alias in node.names:
        spec = ImportSpec(module=alias.name, asname=alias.asname)
        scope.imports.setdefault(spec.bound_name, []).append(spec)
        if alias.name == "abc":
            scope.abc_modules.add(spec.bound_name)


def _record_import_from(node: ast.ImportFrom, scope: _ModuleScope, module: str) -> None:
    source_module = _absolute_module(node, module)
    if source_module is None:
        return
    for alias in node.names:
        if alias.name == "*":
            scope.star_import = True
            continue
        spec = ImportSpec(module=source_module, name=alias.name, asname=alias.asname)
        scope.imports.setdefault(spec.bound_name, []).append(spec)
        if source_module == "abc" and alias.name == "abstractmethod":
            scope.abstract_names.add(spec.bound_name)


def _defined_names(node: ast.stmt) -> list[str]:
    if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
        return [node.name]
    if isinstance(node, ast.Assign):
        parts = [part for target in node.targets for part in ast.walk(target)]
        return [part.id for part in parts if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Store)]
    if isinstance(node, ast.AnnAssign | ast.AugAssign) and isinstance(node.target, ast.Name):
        return [node.target.id]
    if isinstance(node, ast.TypeAlias) and isinstance(node.name, ast.Name):
        return [node.name.id]
    return []


def _nested_bodies(node: ast.stmt) -> list[list[ast.stmt]]:
    if isinstance(node, ast.If):
        return [node.body, node.orelse]
    if isinstance(node, ast.Try):
        return [node.body, *(handler.body for handler in node.handlers), node.orelse, node.finalbody]
    return []


def _absolute_module(node: ast.ImportFrom, module: str) -> str | None:
    """Return the absolute module of a ``from`` import, resolving relative levels against *module*."""
    if node.level == 0:
        return node.module
    package = module.split(".")[:-1]
    if node.level - 1 > len(package) - 1:
        return None
    base = package[: len(package) - (node.level - 1)]
    return ".".join([*base, node.module] if node.module else base)


def _is_abstract(decorator: ast.expr, scope: _ModuleScope) -> bool:
    if isinstance(decorator, ast.Name):
        return decorator.id in scope.abstract_names
    if isinstance(decorator, ast.Attribute) and isinstance(decorator.value, ast.Name):
        return decorator.attr == "abstractmethod" and decorator.value.id in scope.abc_modules
    return False


def _is_generic(base: ast.expr) -> bool:
    if isinstance(base, ast.Subscript):
        target = base.value
        name = target.id if isinstance(target, ast.Name) else target.attr if isinstance(target, ast.Attribute) else ""
        return name in {"Generic", "Protocol"}
    return False


def _params(args: ast.arguments, body: _ClassBody, used: list[str]) -> list[GatewayParam]:
    """Return the parameters in declaration order, with ``/`` and ``*`` markers where the signature has them."""
    params: list[GatewayParam] = []
    positional = [*args.posonlyargs, *args.args]
    first_default = len(positional) - len(args.defaults)
    for index, arg in enumerate(positional):
        default = args.defaults[index - first_default] if index >= first_default else None
        params.append(_param(arg, default, "positional", body, used))
        if args.posonlyargs and index == len(args.posonlyargs) - 1:
            params.append(GatewayParam(text="/"))
    if args.vararg is not None:
        vararg = _param(args.vararg, None, "var_positional", body, used)
        params.append(GatewayParam(text=f"*{vararg.text}", name=vararg.name, kind="var_positional"))
    elif args.kwonlyargs:
        params.append(GatewayParam(text="*"))
    for arg, kw_default in zip(args.kwonlyargs, args.kw_defaults, strict=True):
        params.append(_param(arg, kw_default, "keyword", body, used))
    if args.kwarg is not None:
        kwarg = _param(args.kwarg, None, "var_keyword", body, used)
        params.append(GatewayParam(text=f"**{kwarg.text}", name=kwarg.name, kind="var_keyword"))
    return params


def _param(arg: ast.arg, default: ast.expr | None, kind: str, body: _ClassBody, used: list[str]) -> GatewayParam:
    text = arg.arg
    if arg.annotation is not None:
        text += f": {_annotation(arg.annotation, body, used)}"
    if default is not None:
        value = _value(default, body, used)
        text += f" = {value}" if arg.annotation is not None else f"={value}"
    required = default is None and kind in {"positional", "keyword"}
    return GatewayParam(text=text, name=arg.arg, kind=kind, required=required)


def _annotation(node: ast.expr | ast.type_param, body: _ClassBody, used: list[str]) -> str:
    """Return the annotation (or type parameter) without quotes, since generated files postpone annotations.

    The text is copied as it is written when nothing in it changes. A comment or a line break also counts as a
    change: a copied comment would swallow the rest of the stub's signature.
    """
    text = ast.get_source_segment(body.source, node)
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and (parsed := _parse_type(node.value)):
        text, node = node.value.strip(), parsed
    node, unquoted = _unquote(node, body)
    node, changed = _through_class(node, body)
    _collect_names(node, body, used)
    if unquoted or changed or text is None or "#" in text or not text.isprintable():
        return _unparse(node)
    return text


def _value(node: ast.expr, body: _ClassBody, used: list[str]) -> str:
    """Return the text of a default or a decorator, on one line."""
    text = ast.get_source_segment(body.source, node)
    node, changed = _through_class(node, body)
    _collect_names(node, body, used)
    return _unparse(node) if changed or text is None or "\n" in text else text


def _parse_type(text: str) -> ast.expr | None:
    try:
        return ast.parse(text.strip(), mode="eval").body
    except SyntaxError:
        return None


def _unquote[Node: ast.AST](node: Node, body: _ClassBody) -> tuple[Node, bool]:
    """Return *node* with the quoted types inside it (``list["Book"]``) unquoted, and whether there were any.

    The strings of ``Literal`` and the metadata of ``Annotated`` are values, not types, so they stay as they are.
    """
    changed = False

    class _Unquote(ast.NodeTransformer):
        @override
        def visit_Constant(self, constant: ast.Constant) -> ast.expr:
            nonlocal changed
            parsed = _parse_type(constant.value) if isinstance(constant.value, str) else None
            if parsed is None:
                return constant
            changed = True
            unquoted: ast.expr = self.visit(parsed)
            return unquoted

        @override
        def visit_Subscript(self, subscript: ast.Subscript) -> ast.AST:
            name = _imported_name(subscript.value, body)
            if name == "Literal":
                return subscript
            if name == "Annotated" and isinstance(subscript.slice, ast.Tuple):
                subscript.slice.elts[0] = self.visit(subscript.slice.elts[0])
                return subscript
            return self.generic_visit(subscript)

    return _Unquote().visit(node), changed


def _imported_name(node: ast.expr, body: _ClassBody) -> str | None:
    """The name *node* has in the module it comes from: ``Literal`` for ``typing.Literal`` and for an alias of it."""
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return body.imports[node.id][0].name if node.id in body.imports else node.id
    return None


def _collect_names(node: ast.AST, body: _ClassBody, used: list[str]) -> None:
    """Append the names *node* reads from outside itself, so not a lambda's parameters or a comprehension's variables.

    The gateway class needs no import: every generated file with stubs has it. Strings left in an annotation
    (``Literal["a"]``) are values, not names.
    """
    used.extend(name.id for name in _free_names(node) if name.id != body.class_name)


def _free_names(node: ast.AST) -> list[ast.Name]:
    names = [child for child in ast.walk(node) if isinstance(child, ast.Name)]
    bound = {child.arg for child in ast.walk(node) if isinstance(child, ast.arg)}
    bound.update(name.id for name in names if isinstance(name.ctx, ast.Store))
    return [name for name in names if name.id not in bound]


def _class_members(gateway_class: ast.ClassDef) -> dict[str, ast.expr | None]:
    """Constants, nested classes and type aliases of the class body, with the value of each private constant.

    Methods are left out: with ``def list(self)`` in the class, ``list[Book]`` still means the builtin. A private
    constant that is assigned twice, or together with other names, has no single value to return.
    """
    members: dict[str, ast.expr | None] = {}
    for node in gateway_class.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        names = _defined_names(node)
        value = node.value if isinstance(node, ast.Assign | ast.AnnAssign) and len(names) == 1 else None
        for name in names:
            members[name] = value if _is_private(name) and name not in members else None
    return members


def _is_private(name: str) -> bool:
    return name.startswith("__") and not name.endswith("__")


def _through_class[Node: ast.AST](node: Node, body: _ClassBody) -> tuple[Node, bool]:
    """Return *node* with the class's own names read through the class (``PAGE`` as ``BookRepository.PAGE``).

    A default is evaluated outside the gateway class in a stub, where the bare name doesn't exist. Python renames
    the private names of a class (``__LIMIT``), so a private constant is written by its value; one without a
    single value is read by its new name, which works but which mypy reports.
    """
    own = {id(name) for name in _free_names(node) if name.id in body.members}
    if not own:
        return node, False

    class _Qualify(ast.NodeTransformer):
        @override
        def visit_Name(self, name: ast.Name) -> ast.expr:
            if id(name) not in own:
                return name
            value = body.members[name.id]
            if value is not None:
                return _through_class(copy.deepcopy(value), body)[0]
            attr = f"_{body.class_name.lstrip('_')}{name.id}" if _is_private(name.id) else name.id
            return ast.Attribute(value=ast.Name(id=body.class_name, ctx=ast.Load()), attr=attr, ctx=ast.Load())

    return _Qualify().visit(node), True


def _unparse(node: ast.AST) -> str:
    """``ast.unparse`` with strings in double quotes, as ``ruff format`` writes them."""

    class _DoubleQuotes(ast.NodeTransformer):
        @override
        def visit_Constant(self, constant: ast.Constant) -> ast.expr:
            text = repr(constant.value)
            if not isinstance(constant.value, str) or '"' in text:
                return constant
            return ast.Name(id=f'"{text[1:-1]}"', ctx=ast.Load())

        @override
        def visit_JoinedStr(self, joined: ast.JoinedStr) -> ast.expr:
            text = ast.unparse(joined)
            return joined if '"' in text else ast.Name(id=f'f"{text[2:-1]}"', ctx=ast.Load())

    return ast.unparse(_DoubleQuotes().visit(node))
