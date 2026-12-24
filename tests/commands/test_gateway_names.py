"""Tests for the gateway names that gda takes in --gateway and guc in --uses."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from scaffold_ca_python.cli import app
from tests.helpers import strip_ansi

runner = CliRunner()


def _gateway_path(project_root: Path, model: str) -> Path:
    return project_root / "src" / "my_app" / "domain" / "model" / model / "gateways" / f"{model}_repository.py"


def _gm(name: str) -> None:
    result = runner.invoke(app, ["gm", "--name", name], catch_exceptions=False)
    assert result.exit_code == 0, result.output


def _run_with_gateway(command: str, gateway: str) -> Result:
    args = {
        "gda": ["gda", "--type", "psycopg", "--gateway", gateway],
        "guc": ["guc", "--name", "get_books", "--uses", gateway],
    }
    return runner.invoke(app, args[command])


def _project_files(project_root: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in project_root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("command", ["gda", "guc"])
@pytest.mark.parametrize("stem", ["BookRepository", "bookRepository", "_book_repository", "book__repository", "x"])
def test_a_gateway_file_named_by_hand_is_accepted(project_root: Path, command: str, stem: str) -> None:
    _gm("book")
    class_name = "X" if stem == "x" else "BookRepository"
    _gateway_path(project_root, "book").with_name(f"{stem}.py").write_text(
        f"from abc import ABC\n\n\nclass {class_name}(ABC): ...\n",
        encoding="utf-8",
    )
    before = _project_files(project_root)

    result = _run_with_gateway(command, stem)

    assert result.exit_code == 0, result.output
    created = {
        path: path.read_text(encoding="utf-8")
        for path in _project_files(project_root)
        if path not in before and path.suffix == ".py"
    }
    for path, source in created.items():
        compile(source, str(path), "exec")
    everything = "".join(created.values())
    assert f"from my_app.domain.model.book.gateways.{stem} import {class_name}\n" in everything


@pytest.mark.parametrize("command", ["gda", "guc"])
@pytest.mark.parametrize(
    "gateway",
    [
        "../../../../outside",
        "../gateways/book_repository",
        "sub/book_repository",
        "Book_Repository",
        "book_repository.py",
        "[/red]",
    ],
)
def test_a_gateway_must_match_a_file_name_exactly(project_root: Path, command: str, gateway: str) -> None:
    _gm("book")
    # Not valid Python: reading it would report this file instead of the name.
    (project_root / "src" / "my_app" / "outside.py").write_text("def broken(:\n", encoding="utf-8")
    subfolder = _gateway_path(project_root, "book").with_name("sub")
    subfolder.mkdir()
    (subfolder / "book_repository.py").write_text("", encoding="utf-8")
    before = _project_files(project_root)

    result = _run_with_gateway(command, gateway)

    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, out
    assert isinstance(result.exception, SystemExit)
    assert f"Error: Gateway '{gateway}' not found in domain/model/*/gateways/." in out
    assert "Hint: Available gateways: book_repository." in out
    assert _project_files(project_root) == before


@pytest.mark.parametrize("command", ["gda", "guc"])
def test_the_gateways_package_file_is_not_a_gateway(project_root: Path, command: str) -> None:
    _gm("book")
    before = _project_files(project_root)
    result = _run_with_gateway(command, "__init__")
    assert result.exit_code == 1
    assert _project_files(project_root) == before


@pytest.mark.parametrize(("command", "gateway"), [("gda", "a_folder"), ("guc", "a_folder"), ("gda", "nul")])
def test_a_gateway_that_is_not_a_file_is_not_found(project_root: Path, command: str, gateway: str) -> None:
    # On Windows 10, "nul.py" names a device and exists in every folder.
    _gm("book")
    _gateway_path(project_root, "book").with_name("a_folder.py").mkdir()
    result = _run_with_gateway(command, gateway)
    assert result.exit_code == 1
    assert f"Gateway '{gateway}' not found" in " ".join(strip_ansi(result.output).split())


@pytest.mark.parametrize("command", ["gda", "guc"])
@pytest.mark.parametrize("stem", ["book-store", "class", "2books"])
def test_a_gateway_file_that_python_cannot_import_exits_1(project_root: Path, command: str, stem: str) -> None:
    _gm("book")
    _gateway_path(project_root, "book").with_name(f"{stem}.py").write_text("", encoding="utf-8")
    before = _project_files(project_root)

    result = _run_with_gateway(command, stem)

    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, out
    assert f"Error: Gateway file '{stem}.py' can't be imported: '{stem}' is not a valid Python module name." in out
    assert "Hint: Rename the file" in out
    assert _project_files(project_root) == before


@pytest.mark.parametrize("gateway", ["", " "])
def test_an_empty_gateway_option_exits_1(project_root: Path, gateway: str) -> None:
    _gm("book")
    before = _project_files(project_root)
    result = _run_with_gateway("gda", gateway)
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, out
    assert "Error: --gateway is empty." in out
    assert "Hint: Pass a gateway name, or leave --gateway out." in out
    assert _project_files(project_root) == before


@pytest.mark.parametrize(
    "uses",
    ["", " ", ",", " , ", "book_repository,", ",book_repository", "book_repository,,book_repository"],
)
def test_an_empty_name_in_uses_exits_1(project_root: Path, uses: str) -> None:
    _gm("book")
    before = _project_files(project_root)
    result = _run_with_gateway("guc", uses)
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, out
    assert "Error: --uses has an empty gateway name." in out
    assert "Hint: Separate the names with one comma" in out
    assert _project_files(project_root) == before


def test_uses_accepts_spaces_around_the_commas(project_root: Path) -> None:
    _gm("book")
    _gm("order")
    result = _run_with_gateway("guc", " book_repository , order_repository ")
    assert result.exit_code == 0, result.output


def test_a_gateway_repeated_in_uses_exits_1(project_root: Path) -> None:
    _gm("book")
    _gm("order")
    before = _project_files(project_root)
    result = _run_with_gateway("guc", "book_repository,order_repository, book_repository")
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, out
    assert "Error: --uses repeats 'book_repository'." in out
    assert "Hint: Pass each gateway once." in out
    assert _project_files(project_root) == before


@pytest.mark.parametrize("stem", ["BookRepository", "_book_repository", "book_repository"])
def test_the_suggested_adapter_command_runs_for_a_gateway_named_by_hand(project_root: Path, stem: str) -> None:
    _gm("book")
    _gateway_path(project_root, "book").with_name(f"{stem}.py").write_text(
        "from abc import ABC\n\n\nclass BookRepository(ABC): ...\n", encoding="utf-8"
    )
    out = " ".join(strip_ansi(_run_with_gateway("guc", stem).output).split())
    command = f"gda --type generic --name book_repository_adapter --gateway {stem}"
    assert f"Run: scaffold {command}" in out
    result = runner.invoke(app, command.split())
    assert result.exit_code == 0, result.output
