"""Shared utilities for CLI commands."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Iterable
from keyword import iskeyword
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Literal, NoReturn, cast, overload

import typer
from rich.console import Console
from rich.markup import escape
from rich.tree import Tree

from scaffold_ca_python.core.errors import ScaffoldError
from scaffold_ca_python.core.gateway_contract import read_gateway_contract
from scaffold_ca_python.core.import_merge import ImportBlockError, ImportClashError
from scaffold_ca_python.core.name_utils import to_pascal_case
from scaffold_ca_python.core.project_detector import (
    MissingScaffoldSectionError,
    find_project_root,
    load_project_context,
)

if TYPE_CHECKING:
    from scaffold_ca_python.core.gateway_contract import GatewayContract
    from scaffold_ca_python.core.module_builder import ModuleBuilder
    from scaffold_ca_python.factory import ModuleFactory
    from scaffold_ca_python.models.context import ProjectContext

console = Console()

PROJECT_NOT_FOUND = "No scaffold-ca-python project found. Run 'scaffold ca' first."


def fail(message: str, hint: str | None = None, *, code: int = 1) -> NoReturn:
    """Print an error (and optional hint) then exit."""
    console.print(f"[red]Error:[/red] {message}")
    if hint is not None:
        console.print(f"[dim]Hint:[/dim] {hint}")
    raise typer.Exit(code=code) from None


def dry_run_option(help: str = "Preview without writing.") -> typer.models.OptionInfo:
    """Return a ``--dry-run/--no-dry-run`` Typer option."""
    return cast(
        typer.models.OptionInfo,
        typer.Option("--dry-run/--no-dry-run", help=help, rich_help_panel="Options", show_default=True),
    )


DryRun = Annotated[bool, dry_run_option("Preview without writing.")]
DryRunDelete = Annotated[bool, dry_run_option("Preview deletion without removing files.")]
DryRunProject = Annotated[bool, dry_run_option("Preview files without writing.")]
DryRunValidate = Annotated[bool, dry_run_option("Print results but always exit 0.")]
DryRunUpdate = Annotated[bool, dry_run_option("Preview commands without running.")]


def require_project_root(not_found_message: str | None = PROJECT_NOT_FOUND) -> Path:
    """Return the project root, or exit 1 if not found.

    Args:
        not_found_message: Text to print on failure. Pass ``None`` to print the
            ``ScaffoldError`` text from ``find_project_root`` instead.
    """
    try:
        return find_project_root()
    except MissingScaffoldSectionError as exc:
        fail(escape(str(exc)))
    except ScaffoldError as exc:
        fail(not_found_message or str(exc))


def validate_name_or_exit(name: str, validator: Callable[[str], object]) -> None:
    """Run *validator* on *name*, calling ``fail()`` if it raises ``ScaffoldError``."""
    try:
        validator(name)
    except ScaffoldError as exc:
        fail(str(exc))


def ensure_absent(
    path: Path,
    project_root: Path,
    *,
    kind: Literal["File", "Directory"],
    hint: str,
) -> None:
    """Exit 1 if *path* already exists."""
    if not path.exists():
        return
    rel = path.relative_to(project_root)
    suffix = "/" if kind == "Directory" else ""
    fail(f"{kind} '{rel}{suffix}' already exists.", hint=hint)


def print_dry_run_tree(title: str, paths: Iterable[Path], base: Path) -> None:
    """Render a Rich tree of *paths* (sorted, relative to *base*) with a dry-run label."""
    tree = Tree(f"[bold]{title}[/bold] (dry run)")
    for p in sorted(paths):
        try:
            tree.add(str(p.relative_to(base)))
        except ValueError:
            tree.add(str(p))
    console.print(tree)


def print_pending_dependencies(builder: ModuleBuilder) -> None:
    """Print dry-run summaries for queued dependency injections."""
    if builder.pending_dependencies:
        target = escape("[project.dependencies]")
        console.print(f"[dim]Would add to {target}: {escape(', '.join(builder.pending_dependencies))}[/dim]")
    for grp, pkgs in builder.pending_group_dependencies.items():
        target = escape(f"[dependency-groups.{grp}]")
        console.print(f"[dim]Would add to {target}: {escape(', '.join(pkgs))}[/dim]")


def _ruff_available() -> bool:
    import importlib.util

    return importlib.util.find_spec("ruff") is not None


def auto_format_project(project_root: Path, paths: list[Path] | None = None) -> None:
    """Run ruff check --fix (I rules) then ruff format on *paths* (default: whole project), best-effort.

    Warns and skips when ruff is not importable in the active interpreter.
    """
    import sys

    if not _ruff_available():
        console.print(
            "[yellow]⚠[/yellow] ruff is not available, so generated files were not formatted.\n"
            "  [dim]Hint:[/dim] Run 'uv run ruff check --select I --fix . && uv run ruff format .' in the project."
        )
        return
    if paths is None:
        targets = ["."]
    else:
        targets = [str(p.relative_to(project_root)) for p in paths if p.suffix == ".py" and p.is_file()]
        if not targets:
            return
    ruff = [sys.executable, "-m", "ruff"]
    for cmd in (
        [*ruff, "check", "--fix", "--select", "I", "--quiet", "--no-cache", *targets],
        [*ruff, "format", "--quiet", "--no-cache", *targets],
        [*ruff, "check", "--fix", "--select", "I", "--quiet", "--no-cache", *targets],
    ):
        try:
            subprocess.run(cmd, cwd=project_root, check=False, capture_output=True)
        except FileNotFoundError:
            return


def build_and_persist(factory: ModuleFactory, builder: ModuleBuilder) -> list[Path]:
    """Build and persist module operations, returning the affected paths."""
    factory.build(builder)
    paths = builder.persist()
    if not builder.dry_run:
        auto_format_project(builder.project_root)
    return paths


_TEMPLATE_BUG_HINT = (
    "This is a bug in a scaffold template. Please report it, with the command you ran, at "
    "https://github.com/bancolombia/scaffold-clean-architecture-py/issues."
)


def build_with_gateway_stubs(factory: ModuleFactory, builder: ModuleBuilder) -> list[Path]:
    """Run ``build_and_persist``, exiting 1 when the imports the gateway stubs need can't be added.

    Nothing is written in that case: imports are added while building, before anything is persisted.
    """
    try:
        return build_and_persist(factory, builder)
    except ImportClashError as exc:
        fail(
            escape(str(exc)),
            hint="In the gateway file, import it under another name (`from module import Name as Alias`) "
            "and run the command again.",
        )
    except ImportBlockError as exc:
        fail(escape(str(exc)), hint=_TEMPLATE_BUG_HINT)


def _printable(text: str) -> str:
    """Escape control characters, so text read from a gateway file can't drive the terminal."""
    return "".join(char if char.isprintable() else char.encode("unicode_escape").decode("ascii") for char in text)


_LEGACY_MIGRATION_HINT = (
    "Run [bold]scaffold up[/bold] to migrate from dependency-injector to wireup "
    "(or install the agent skill with [bold]scaffold install-skill migrate-di[/bold])."
)


def require_wireup_context(
    project_root: Path | None = None,
    *,
    not_found_message: str | None = PROJECT_NOT_FOUND,
) -> tuple[Path, ProjectContext]:
    """Resolve project root, load context, and exit if the project is legacy."""
    root = project_root or require_project_root(not_found_message)
    ctx = load_project_context(root)
    require_wireup_project(ctx)
    return root, ctx


@overload
def show_help_if_missing(ctx: typer.Context, value: str) -> str: ...


@overload
def show_help_if_missing(ctx: typer.Context, value: None) -> NoReturn: ...


def show_help_if_missing(ctx: typer.Context, value: str | None) -> str:
    """Show help and exit when a required argument is missing."""
    if value is None:
        typer.echo(ctx.get_help())
        raise typer.Exit()
    return value


def register_with_alias(
    app: typer.Typer,
    name: str,
    alias: str,
    fn: Callable[..., None],
    *,
    help: str,
    epilog: str,
) -> None:
    """Register a command and its hidden alias."""
    app.command(name, help=help, epilog=epilog)(fn)
    app.command(alias, hidden=True, help=help, epilog=epilog)(fn)


def require_wireup_project(ctx: ProjectContext) -> None:
    """Exit with code 1 when *ctx* is a legacy project (scaffold_version absent)."""
    if ctx.is_legacy:
        fail(
            f"Project [bold]{ctx.name}[/bold] was generated with scaffold-ca-python ≤ 0.5.0 (dependency-injector).\n"
            "[dim]This scaffolder only modifies wireup projects (1.0.0+). "
            f"{_LEGACY_MIGRATION_HINT}[/dim]"
        )


def list_gateways(src_pkg_root: Path) -> list[str]:
    """Return the sorted gateway module names under domain/model/*/gateways/."""
    return sorted(p.stem for p in _gateway_files(src_pkg_root))


def _gateway_files(src_pkg_root: Path) -> list[Path]:
    files = (src_pkg_root / "domain" / "model").glob("*/gateways/*.py")
    return sorted(p for p in files if p.stem != "__init__" and p.is_file())


def gateway_not_found_hint(src_pkg_root: Path, *, retry: str = "") -> str:
    """Hint for an unknown gateway: list the existing ones and the naming convention."""
    available = list_gateways(src_pkg_root)
    if available:
        hint = f"Available gateways: {', '.join(available)}. 'scaffold gm --name <model>' creates '<model>_repository'."
    else:
        hint = "No gateways yet. Run 'scaffold gm --name <model>' to create one."
    return f"{hint} {retry}".rstrip()


def load_gateway_contract(project_ctx: ProjectContext, gateway_name: str, model_module: str) -> GatewayContract:
    """Read the abstract methods of a gateway, exiting 1 when its file can't be parsed.

    Warns when the file doesn't have the gateway's class, and about what the stubs can't cover: names whose
    import can't be found, and base classes whose abstract methods are not read.
    """
    class_name = to_pascal_case(gateway_name)
    path = project_ctx.src_pkg_root / "domain" / "model" / model_module / "gateways" / f"{gateway_name}.py"
    module = f"{project_ctx.python_package}.domain.model.{model_module}.gateways.{gateway_name}"
    try:
        contract = read_gateway_contract(path, class_name, module)
    except ScaffoldError as exc:
        fail(escape(str(exc)), hint="Fix the gateway file and run the command again.")
    if contract.missing_class:
        console.print(
            f"[yellow]⚠[/yellow] {gateway_name}.py has no class {class_name}, which the generated files import.\n"
            "  [dim]Hint:[/dim] Rename the class or the file so that they match."
        )
    if contract.unresolved_names:
        names = ", ".join(contract.unresolved_names)
        console.print(
            f"[yellow]⚠[/yellow] {class_name} uses names whose import was not found: {escape(names)}.\n"
            "  [dim]Hint:[/dim] Import or define them in the generated files."
        )
    if contract.other_bases:
        bases = _printable(", ".join(contract.other_bases))
        console.print(
            f"[yellow]⚠[/yellow] {class_name} extends {escape(bases)}: "
            "abstract methods inherited from it get no stubs.\n"
            "  [dim]Hint:[/dim] Implement them in the generated classes."
        )
    return contract


def find_gateway(src_pkg_root: Path, gateway_name: str) -> str | None:
    """Return the name of the model directory whose ``gateways/`` folder has *gateway_name*, or None.

    The name is compared with the files on disk, never joined into a path: ``../x``, or other capitals on a
    case-insensitive file system, would find a file that the generated import can't reach.
    """
    return next((p.parents[1].name for p in _gateway_files(src_pkg_root) if p.stem == gateway_name), None)


def require_gateway(src_pkg_root: Path, gateway_name: str, *, retry: str = "") -> str:
    """Return the model directory of a gateway, exiting 1 when it has no file or Python can't import that file."""
    name = escape(gateway_name)
    model_module = find_gateway(src_pkg_root, gateway_name)
    if model_module is None:
        fail(
            f"Gateway '{name}' not found in domain/model/*/gateways/.",
            hint=gateway_not_found_hint(src_pkg_root, retry=retry),
        )
    if not gateway_name.isidentifier() or iskeyword(gateway_name):
        fail(
            f"Gateway file '{name}.py' can't be imported: '{name}' is not a valid Python module name.",
            hint="Rename the file, for example to snake_case, and run the command again.",
        )
    return model_module
