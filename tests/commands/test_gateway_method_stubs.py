"""Tests for the stubs that gda and guc write from the abstract methods of a gateway."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from scaffold_ca_python.cli import app
from scaffold_ca_python.core import module_builder
from scaffold_ca_python.core.import_merge import ImportBlockError
from tests.gateway_sources import write_gateway
from tests.helpers import strip_ansi

runner = CliRunner()

_ADAPTERS = Path("src") / "my_app" / "infrastructure" / "driven_adapters"


def _gateway_path(project_root: Path, model: str) -> Path:
    return project_root / "src" / "my_app" / "domain" / "model" / model / "gateways" / f"{model}_repository.py"


def _gm(name: str) -> None:
    result = runner.invoke(app, ["gm", "--name", name], catch_exceptions=False)
    assert result.exit_code == 0, result.output


def test_generic_adapter_gets_a_stub_per_abstract_method(project_root: Path) -> None:
    _gm("book")
    write_gateway(project_root, "book")
    result = runner.invoke(
        app,
        ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"],
        catch_exceptions=False,
    )
    assert result.exit_code == 0, result.output
    source = (project_root / _ADAPTERS / "book_store" / "adapter.py").read_text(encoding="utf-8")
    assert "    async def find_all(self) -> list[Book]:\n        raise NotImplementedError\n" in source
    assert "from collections.abc import Sequence\nfrom datetime import date\n" in source
    assert "from my_app.domain.model.book.book import Book\n" in source
    test = (project_root / "src" / "tests" / "infrastructure" / "driven_adapters" / "book_store").glob("test_*.py")
    test_source = next(test).read_text(encoding="utf-8")
    assert "from unittest.mock import ANY\n" in test_source
    assert "await adapter.find_by_id(ANY)" in test_source
    assert "adapter.count()" in test_source
    assert "await adapter.save_many(ANY, batch_size=ANY)" in test_source
    assert "_ = adapter.label" in test_source


def test_empty_gateway_adds_no_stub_and_no_import(project_root: Path) -> None:
    _gm("book")
    result = runner.invoke(
        app,
        ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"],
        catch_exceptions=False,
    )
    assert result.exit_code == 0, result.output
    source = (project_root / _ADAPTERS / "book_store" / "adapter.py").read_text(encoding="utf-8")
    assert "NotImplementedError" in source  # the template's own execute() keeps its body
    assert "async def find_all" not in source
    assert "collections.abc" not in source


def test_helper_collision_keeps_the_adapter_method_and_says_so(project_root: Path) -> None:
    _gm("vault")
    write_gateway(project_root, "vault", variant="secrets")
    result = runner.invoke(app, ["gda", "--type", "secrets", "--gateway", "vault_repository"], catch_exceptions=False)
    assert result.exit_code == 0, result.output
    out = " ".join(strip_ansi(result.output).split())
    assert "The adapter already has 'get_secret', so it gets no stub for VaultRepository.get_secret" in out
    source = (project_root / _ADAPTERS / "secrets" / "secrets_adapter.py").read_text(encoding="utf-8")
    assert source.count("async def get_secret(") == 1
    assert "    async def rotate(self, secret_name: str) -> None:\n" in source
    assert "Mapping" not in source, "only the skipped get_secret uses Mapping"


def test_stubs_without_required_arguments_do_not_import_any(project_root: Path) -> None:
    _gm("book")
    write_gateway(project_root, "book", variant="minimal")
    result = runner.invoke(app, ["gda", "--type", "psycopg", "--gateway", "book_repository"], catch_exceptions=False)
    assert result.exit_code == 0, result.output
    source = (project_root / _ADAPTERS / "psycopg" / "psycopg_repository.py").read_text(encoding="utf-8")
    assert "    async def find_all(self) -> list[Book]:\n" in source
    test = project_root / "src" / "tests" / "infrastructure" / "driven_adapters" / "psycopg" / "test_psycopg_adapter.py"
    test_source = test.read_text(encoding="utf-8")
    assert "await PsycopgRepository(MagicMock()).find_all()" in test_source
    assert "ANY" not in test_source


@pytest.mark.parametrize("command", ["gda", "guc"])
def test_invalid_gateway_exits_1_without_echoing_its_source(project_root: Path, command: str) -> None:
    _gm("book")
    _gateway_path(project_root, "book").write_text('TOKEN = "s3cr3t-value"\nclass BookRepository(:\n', encoding="utf-8")
    args = (
        ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"]
        if command == "gda"
        else ["guc", "--name", "create_book", "--uses", "book_repository"]
    )
    result = runner.invoke(app, args)
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, result.output
    assert "Gateway file 'book_repository.py' is not valid Python (line 2)." in out
    assert "Fix the gateway file and run the command again." in out
    assert "s3cr3t-value" not in result.output
    assert not (project_root / _ADAPTERS / "book_store").exists(), "nothing is written when the gateway is invalid"


def test_gateway_that_is_not_utf8_exits_1(project_root: Path) -> None:
    _gm("book")
    _gateway_path(project_root, "book").write_bytes(b"class BookRepository:\n    x = '\xff\xfe'\n")
    result = runner.invoke(app, ["gda", "--type", "generic", "--name", "store", "--gateway", "book_repository"])
    assert result.exit_code == 1, result.output
    assert "Cannot decode gateway file 'book_repository.py': it is not UTF-8" in " ".join(
        strip_ansi(result.output).split()
    )


def test_unresolved_names_and_other_bases_are_warned(project_root: Path) -> None:
    _gm("book")
    _gateway_path(project_root, "book").write_text(
        '"""Gateway."""\n\nfrom abc import abstractmethod\n\n\nclass Base:\n    pass\n\n\n'
        "class BookRepository(Base):\n    @abstractmethod\n    async def price(self) -> Money: ...\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app,
        ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"],
        catch_exceptions=False,
    )
    assert result.exit_code == 0, result.output
    out = " ".join(strip_ansi(result.output).split())
    assert "BookRepository uses names whose import was not found: Money." in out
    assert "BookRepository extends Base: abstract methods inherited from it get no stubs." in out


def test_gateway_without_its_class_adds_no_stub(project_root: Path) -> None:
    _gm("book")
    _gateway_path(project_root, "book").write_text(
        '"""Gateway."""\n\nfrom abc import ABC, abstractmethod\n\n\nclass Other(ABC):\n'
        "    @abstractmethod\n    def find(self) -> int: ...\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        app,
        ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"],
        catch_exceptions=False,
    )
    assert result.exit_code == 0, result.output
    assert "def find" not in (project_root / _ADAPTERS / "book_store" / "adapter.py").read_text(encoding="utf-8")


def test_use_case_fakes_get_stubs_for_every_gateway(project_root: Path) -> None:
    _gm("book")
    _gm("order")
    write_gateway(project_root, "book")
    write_gateway(project_root, "order")
    result = runner.invoke(
        app, ["guc", "--name", "create_order", "--uses", "order_repository,book_repository"], catch_exceptions=False
    )
    assert result.exit_code == 0, result.output
    tests = list((project_root / "src" / "tests").rglob("test_create_order_usecase*.py"))
    assert tests, "guc writes tests for the use case"
    for test in tests:
        source = test.read_text(encoding="utf-8")
        assert source.index("class _FakeBookRepository") < source.index("class _FakeOrderRepository")
        assert "    async def find_all(self) -> list[Book]:\n" in source
        assert "    async def find_all(self) -> list[Order]:\n" in source
        assert source.count("from collections.abc import Sequence\n") == 1


_CLASHING_GATEWAY = (
    '"""Gateway."""\n\nfrom abc import ABC, abstractmethod\n\nfrom {module} import {name}\n\n\n'
    "class {cls}Repository(ABC):\n    @abstractmethod\n    async def open(self) -> {name}: ...\n"
)


def test_import_that_clashes_with_the_adapter_exits_1_with_a_hint(project_root: Path) -> None:
    _gm("book")
    _gateway_path(project_root, "book").write_text(
        _CLASHING_GATEWAY.format(module="mylib.db", name="AsyncSession", cls="Book"), encoding="utf-8"
    )
    result = runner.invoke(app, ["gda", "--type", "sqlalchemy", "--gateway", "book_repository"])
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit), repr(result.exception)
    assert "Cannot import 'AsyncSession' from 'mylib.db'" in out
    assert "already imports it from 'sqlalchemy.ext.asyncio'" in out
    assert "import it under another name" in out
    assert not (project_root / _ADAPTERS / "sqlalchemy").exists(), "nothing is written when an import clashes"


def test_gateways_that_import_one_name_from_two_modules_exit_1(project_root: Path) -> None:
    _gm("book")
    _gm("order")
    for model, module in (("book", "mylib.a"), ("order", "mylib.b")):
        _gateway_path(project_root, model).write_text(
            _CLASHING_GATEWAY.format(module=module, name="Handle", cls=model.capitalize()), encoding="utf-8"
        )
    result = runner.invoke(app, ["guc", "--name", "create_order", "--uses", "book_repository,order_repository"])
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit), repr(result.exception)
    assert "Cannot import 'Handle'" in out
    assert "import it under another name" in out


def test_aliased_import_avoids_the_clash(project_root: Path) -> None:
    _gm("book")
    _gateway_path(project_root, "book").write_text(
        _CLASHING_GATEWAY.format(module="mylib.db", name="AsyncSession as DbSession", cls="Book").replace(
            "-> AsyncSession as DbSession", "-> DbSession"
        ),
        encoding="utf-8",
    )
    result = runner.invoke(app, ["gda", "--type", "sqlalchemy", "--gateway", "book_repository"])
    assert result.exit_code == 0, result.output
    source = (project_root / _ADAPTERS / "sqlalchemy" / "sqlalchemy_repository.py").read_text(encoding="utf-8")
    assert "from mylib.db import AsyncSession as DbSession\n" in source
    assert "    async def open(self) -> DbSession:\n" in source


def test_a_template_whose_imports_cannot_be_extended_exits_1_with_a_report_hint(
    project_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _broken(*_args: object) -> str:
        raise ImportBlockError("The rendered module has no import block to add imports to.")

    _gm("book")
    write_gateway(project_root, "book")
    monkeypatch.setattr(module_builder, "add_imports", _broken)
    result = runner.invoke(app, ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"])
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit), repr(result.exception)
    assert "Template 'driven_adapter/generic/adapter.py.jinja2': The rendered module has no import block" in out
    assert "This is a bug in a scaffold template." in out
    assert "https://github.com/bancolombia/scaffold-clean-architecture-py/issues" in out
    assert not (project_root / _ADAPTERS / "book_store").exists(), "nothing is written when a template is broken"


def test_a_gateway_nested_too_deeply_exits_1_without_a_traceback(project_root: Path) -> None:
    _gm("book")
    default = " + ".join(["1"] * 100_000)
    _gateway_path(project_root, "book").write_text(
        "from abc import ABC, abstractmethod\n\n\nclass BookRepository(ABC):\n    @abstractmethod\n"
        f"    def find(self, x: int = {default}) -> None: ...\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"])
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 1, result.output[:500]
    assert result.exception is None or isinstance(result.exception, SystemExit), repr(result.exception)[:500]
    assert "has an expression nested too deeply to read" in out
    assert "Fix the gateway file" in out
    assert not (project_root / _ADAPTERS / "book_store").exists()


def test_other_bases_are_warned_with_a_hint(project_root: Path) -> None:
    _gm("book")
    _gateway_path(project_root, "book").write_text(
        '"""Gateway."""\n\nfrom abc import abstractmethod\n\n\nclass Base:\n    pass\n\n\n'
        "class BookRepository(Base):\n    @abstractmethod\n    async def price(self) -> int: ...\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"])
    assert result.exit_code == 0, result.output
    out = " ".join(strip_ansi(result.output).split())
    assert "abstract methods inherited from it get no stubs. Hint: Implement them in the generated classes." in out


@pytest.mark.parametrize("base", ['Base["{codes}"]', 'Base[f"{{1:{codes}}}"]'], ids=["string", "format spec"])
def test_gateway_text_in_a_warning_cannot_send_terminal_control_codes(project_root: Path, base: str) -> None:
    _gm("book")
    escape, bell = chr(27), chr(7)
    _gateway_path(project_root, "book").write_text(
        "from abc import ABC\n\n\nclass Base: ...\n\n\n"
        f"class BookRepository({base.format(codes=f'{escape}]0;pwned{bell}')}, ABC):\n    pass\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["gda", "--type", "generic", "--name", "book_store", "--gateway", "book_repository"])
    assert result.exit_code == 0, result.output
    assert f"{escape}]0;pwned" not in result.output
    assert bell not in result.output
    assert "\\x1b]0;pwned\\x07" in strip_ansi(result.output)


@pytest.mark.parametrize("command", ["gda", "guc"])
def test_a_gateway_file_without_the_expected_class_is_warned(project_root: Path, command: str) -> None:
    _gm("book")
    _gateway_path(project_root, "book").with_name("license_manager.py").write_text(
        "from abc import ABC\n\n\nclass LicenseManagerGateway(ABC): ...\n", encoding="utf-8"
    )
    args = {
        "gda": ["gda", "--type", "psycopg", "--gateway", "license_manager"],
        "guc": ["guc", "--name", "get_books", "--uses", "license_manager"],
    }
    result = runner.invoke(app, args[command])
    out = " ".join(strip_ansi(result.output).split())
    assert result.exit_code == 0, out
    assert "license_manager.py has no class LicenseManager, which the generated files import." in out
    assert "Hint: Rename the class or the file so that they match." in out


def test_a_gateway_file_with_its_class_is_not_warned(project_root: Path) -> None:
    _gm("book")
    result = runner.invoke(app, ["gda", "--type", "psycopg", "--gateway", "book_repository"])
    assert "has no class" not in " ".join(strip_ansi(result.output).split())
