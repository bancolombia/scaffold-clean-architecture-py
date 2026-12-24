"""Tests for adding imports to a rendered module's import block."""

from __future__ import annotations

import subprocess
import sys

import pytest

from scaffold_ca_python.core.errors import ScaffoldError
from scaffold_ca_python.core.gateway_contract import ImportSpec
from scaffold_ca_python.core.import_merge import ImportBlockError, ImportClashError, add_imports

_PKG = "myapp"

_ADAPTER = '''\
"""Adapter."""

from __future__ import annotations

import wireup
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from myapp.domain.model.book.gateways.book_repository import BookRepository
from myapp.infrastructure.driven_adapters.psycopg.psycopg_config import (
    PsycopgConnectionPool,
)


class Adapter(BookRepository):
    pass
'''


def _ruff_isort_errors(source: str) -> str:
    """Return ruff's I-rule findings for *source* as a module of a project whose first-party package is myapp."""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--isolated",
            "--select",
            "I",
            "--line-length",
            "120",
            "--config",
            f"lint.isort.known-first-party = ['{_PKG}']",
            "--stdin-filename",
            "adapter.py",
            "-",
        ],
        input=source,
        capture_output=True,
        text=True,
        check=False,
    )
    return "" if result.returncode == 0 else result.stdout + result.stderr


def test_ruff_check_used_by_these_tests_rejects_unsorted_imports() -> None:
    assert _ruff_isort_errors("import sys\nimport os\n")
    assert not _ruff_isort_errors("import os\nimport sys\n")


@pytest.mark.parametrize(
    "imports",
    [
        [ImportSpec(module="datetime", name="date")],
        [ImportSpec(module="uuid", name="UUID"), ImportSpec(module="collections.abc", name="Sequence")],
        [ImportSpec(module="datetime")],
        [ImportSpec(module="pydantic", name="BaseModel")],
        [ImportSpec(module="aaa_lib", name="Thing"), ImportSpec(module="zzz_lib", name="Other")],
        [ImportSpec(module="sqlalchemy", name="Select")],
        [ImportSpec(module="sqlalchemy.ext.asyncio", name="AsyncEngine")],
        [ImportSpec(module="myapp.domain.model.book.book", name="Book")],
        [ImportSpec(module="myapp.domain.model.book.gateways.book_repository", name="BookId")],
        [ImportSpec(module="myapp.zeta", name="Z"), ImportSpec(module="myapp.alpha", name="A")],
        [ImportSpec(module="myapp.domain.model.book.book", name="Book", asname="Volume")],
        [ImportSpec(module="collections.abc", name="Sequence", asname="Seq")],
        [ImportSpec(module="typing", name="Literal"), ImportSpec(module="typing", name="Any")],
        [ImportSpec(module="decimal", name="DECIMAL_LIMIT"), ImportSpec(module="decimal", name="Decimal")],
    ],
)
def test_merged_block_passes_ruff_isort(imports: list[ImportSpec]) -> None:
    merged = add_imports(_ADAPTER, imports, _PKG)
    assert _ruff_isort_errors(merged) == ""
    assert merged.endswith("class Adapter(BookRepository):\n    pass\n")
    for spec in imports:
        assert spec.bound_name in merged


def test_existing_statements_keep_their_text() -> None:
    merged = add_imports(_ADAPTER, [ImportSpec(module="datetime", name="date")], _PKG)
    assert (
        "from myapp.infrastructure.driven_adapters.psycopg.psycopg_config import (\n    PsycopgConnectionPool,\n)"
        in merged
    )


def test_stdlib_section_goes_between_future_and_third_party() -> None:
    merged = add_imports(_ADAPTER, [ImportSpec(module="datetime", name="date")], _PKG)
    assert "from __future__ import annotations\n\nfrom datetime import date\n\nimport wireup\n" in merged


def test_a_name_for_an_imported_module_joins_its_statement() -> None:
    merged = add_imports(_ADAPTER, [ImportSpec(module="sqlalchemy", name="Select")], _PKG)
    assert "from sqlalchemy import Select, text\n" in merged


def test_a_name_joins_a_wrapped_statement_and_keeps_it_wrapped() -> None:
    spec = ImportSpec(module="myapp.infrastructure.driven_adapters.psycopg.psycopg_config", name="psycopg_pool")
    merged = add_imports(_ADAPTER, [spec], _PKG)
    assert "import (\n    PsycopgConnectionPool,\n    psycopg_pool,\n)" in merged
    assert _ruff_isort_errors(merged) == ""


def test_a_long_new_statement_is_wrapped() -> None:
    module = "myapp.domain.model." + "very_long_package_name." * 4 + "entity"
    spec = ImportSpec(module=module, name="SomeVeryLongEntityName")
    merged = add_imports(_ADAPTER, [spec], _PKG)
    assert f"from {module} import (\n    SomeVeryLongEntityName,\n)" in merged
    assert _ruff_isort_errors(merged) == ""


def test_an_import_the_block_already_has_is_skipped() -> None:
    merged = add_imports(_ADAPTER, [ImportSpec(module="sqlalchemy", name="text")], _PKG)
    assert merged == _ADAPTER


def test_no_imports_leaves_the_source_unchanged() -> None:
    assert add_imports(_ADAPTER, [], _PKG) == _ADAPTER


def test_a_name_bound_to_another_module_fails_and_names_both() -> None:
    with pytest.raises(ScaffoldError) as exc:
        add_imports(_ADAPTER, [ImportSpec(module="mylib", name="text")], _PKG)
    assert "'text'" in str(exc.value)
    assert "'mylib'" in str(exc.value)
    assert "'sqlalchemy'" in str(exc.value)


def test_two_new_imports_of_one_name_fail() -> None:
    with pytest.raises(ScaffoldError, match="'Item'"):
        add_imports(
            _ADAPTER,
            [ImportSpec(module="myapp.a", name="Item"), ImportSpec(module="myapp.b", name="Item")],
            _PKG,
        )


def test_a_name_clash_raises_the_import_clash_error() -> None:
    with pytest.raises(ImportClashError):
        add_imports(_ADAPTER, [ImportSpec(module="mylib", name="text")], _PKG)


def test_straight_imports_that_share_a_package_do_not_clash() -> None:
    source = _ADAPTER.replace("annotations\n\n", "annotations\n\nimport xml.dom\n\n")
    assert _ruff_isort_errors(source) == "", "the starting block must already be sorted"
    out = add_imports(source, [ImportSpec(module="xml.sax"), ImportSpec(module="xml.etree.ElementTree")], _PKG)
    assert "import xml.dom\nimport xml.etree.ElementTree\nimport xml.sax\n" in out
    assert _ruff_isort_errors(out) == ""


def test_a_name_does_not_join_a_statement_with_an_alias() -> None:
    source = _ADAPTER.replace("annotations\n\n", "annotations\n\nfrom collections.abc import Sequence as Seq\n\n")
    assert _ruff_isort_errors(source) == "", "the starting block must already be sorted"
    out = add_imports(source, [ImportSpec(module="collections.abc", name="Mapping")], _PKG)
    assert "from collections.abc import Mapping\nfrom collections.abc import Sequence as Seq\n" in out
    assert _ruff_isort_errors(out) == ""


def test_first_party_imports_go_before_relative_ones() -> None:
    source = _ADAPTER.replace(
        "    PsycopgConnectionPool,\n)\n", "    PsycopgConnectionPool,\n)\n\nfrom .helpers import tool\n"
    )
    assert _ruff_isort_errors(source) == "", "the starting block must already be sorted"
    out = add_imports(source, [ImportSpec(module="myapp.zzz", name="Zed")], _PKG)
    assert "    PsycopgConnectionPool,\n)\nfrom myapp.zzz import Zed\n\nfrom .helpers import tool\n" in out
    assert _ruff_isort_errors(out) == ""


def test_a_repeated_import_of_a_shared_package_is_added_once() -> None:
    source = _ADAPTER.replace("annotations\n\n", "annotations\n\nimport xml.dom\n\n")
    out = add_imports(source, [ImportSpec(module="xml.sax"), ImportSpec(module="xml.dom")], _PKG)
    assert out.count("import xml.dom\n") == 1
    assert out.count("import xml.sax\n") == 1


def test_a_straight_import_clashes_with_a_name_imported_from_elsewhere() -> None:
    with pytest.raises(ImportClashError, match="'wireup'"):
        add_imports(_ADAPTER, [ImportSpec(module="mylib", name="wireup")], _PKG)


def test_an_aliased_straight_import_clashes_with_a_plain_one() -> None:
    with pytest.raises(ImportClashError, match="'xml'"):
        add_imports(_ADAPTER, [ImportSpec(module="xml.dom"), ImportSpec(module="lxml", asname="xml")], _PKG)


def test_a_module_without_imports_fails() -> None:
    with pytest.raises(ImportBlockError, match="no import block"):
        add_imports('"""Doc."""\n\nX = 1\n', [ImportSpec(module="os")], _PKG)


def test_a_module_that_is_not_valid_python_fails_with_its_line() -> None:
    with pytest.raises(ImportBlockError, match=r"not valid Python \(line 3\)"):
        add_imports('"""Doc."""\nimport os\ndef broken(:\n', [ImportSpec(module="sys")], _PKG)


def test_a_comment_line_inside_the_block_fails_and_names_its_line() -> None:
    source = "import os\n# a comment adding imports would drop\nimport sys\n\nX = 1\n"
    with pytest.raises(ImportBlockError, match="Line 2 .*comment inside its import block"):
        add_imports(source, [ImportSpec(module="json")], _PKG)


def test_a_comment_line_inside_a_section_gap_fails() -> None:
    source = "import os\n\n# third party\nimport wireup\n\nX = 1\n"
    with pytest.raises(ImportBlockError, match="Line 3 .*comment inside its import block"):
        add_imports(source, [ImportSpec(module="json")], _PKG)


def test_comments_before_and_after_the_block_are_kept() -> None:
    source = '"""Doc."""\n\n# before\nimport os\n# after\n\nX = 1\n'

    out = add_imports(source, [ImportSpec(module="json")], _PKG)

    assert "# before\nimport json\nimport os\n# after\n" in out


def test_two_statements_on_one_line_fail() -> None:
    with pytest.raises(ImportBlockError, match="Line 1 .*more than one import statement"):
        add_imports("import os; import sys\n\nX = 1\n", [ImportSpec(module="json")], _PKG)


def test_an_inline_comment_on_the_statement_a_name_joins_fails() -> None:
    source = "from collections.abc import Sequence  # keep\n\nX = 1\n"
    with pytest.raises(ImportBlockError, match="Line 1 .*comment on the import statement that 'Mapping' joins"):
        add_imports(source, [ImportSpec(module="collections.abc", name="Mapping")], _PKG)


def test_a_comment_inside_a_wrapped_statement_a_name_joins_fails() -> None:
    source = "from collections.abc import (\n    Sequence,  # keep\n)\n\nX = 1\n"
    with pytest.raises(ImportBlockError, match="Line 1 .*comment on the import statement that 'Mapping' joins"):
        add_imports(source, [ImportSpec(module="collections.abc", name="Mapping")], _PKG)


def test_a_statement_after_the_import_a_name_joins_fails() -> None:
    source = "from collections.abc import Sequence; X = 1\n"
    with pytest.raises(ImportBlockError, match="Line 1 .*more than one statement"):
        add_imports(source, [ImportSpec(module="collections.abc", name="Mapping")], _PKG)


def test_a_statement_after_an_untouched_import_is_kept() -> None:
    source = "import os; X = 1\n"

    assert add_imports(source, [ImportSpec(module="sys")], _PKG) == "import os; X = 1\nimport sys\n"


def test_an_inline_comment_on_an_untouched_statement_is_kept() -> None:
    source = "import os  # noqa: F401\n\nX = 1\n"

    out = add_imports(source, [ImportSpec(module="sys")], _PKG)

    assert out == "import os  # noqa: F401\nimport sys\n\nX = 1\n"


def test_no_imports_keeps_a_block_with_comments_as_it_is() -> None:
    source = "import os\n# kept, since nothing is added\nimport sys\n\nX = 1\n"

    assert add_imports(source, [], _PKG) == source


def test_import_block_errors_are_scaffold_errors() -> None:
    assert issubclass(ImportBlockError, ScaffoldError)
