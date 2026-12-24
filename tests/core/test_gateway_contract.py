"""Tests for reading the abstract methods of a gateway."""

from __future__ import annotations

from pathlib import Path

import pytest

from scaffold_ca_python.core.errors import ScaffoldError
from scaffold_ca_python.core.gateway_contract import GatewayContract, ImportSpec, read_gateway_contract

_MODULE = "demo.domain.model.book.gateways.book_repository"


def _read(tmp_path: Path, source: str, class_name: str = "BookRepository") -> GatewayContract:
    path = tmp_path / "book_repository.py"
    path.write_text(source, encoding="utf-8")
    return read_gateway_contract(path, class_name, _MODULE)


def test_empty_gateway_has_no_methods(tmp_path: Path) -> None:
    source = 'from abc import ABC\n\n\nclass BookRepository(ABC):\n    """Contract."""\n'
    assert _read(tmp_path, source) == GatewayContract()


def test_missing_class_gives_an_empty_contract(tmp_path: Path) -> None:
    source = "from abc import ABC, abstractmethod\n\n\nclass Other(ABC):\n    @abstractmethod\n    def x(self): ...\n"
    assert _read(tmp_path, source) == GatewayContract(missing_class=True)


def test_invalid_python_fails_with_the_file_and_line_but_not_the_source(tmp_path: Path) -> None:
    with pytest.raises(ScaffoldError) as exc:
        _read(tmp_path, "class BookRepository(ABC):\n    def broken(self SECRET-TEXT\n")
    message = str(exc.value)
    assert "book_repository.py" in message
    assert "line 2" in message
    assert "SECRET-TEXT" not in message


def test_a_missing_file_fails_clearly(tmp_path: Path) -> None:
    path = tmp_path / "book_repository.py"
    with pytest.raises(ScaffoldError, match="^Cannot read gateway file 'book_repository.py': FileNotFoundError"):
        read_gateway_contract(path, "BookRepository", _MODULE)


def test_missing_file_fails_clearly(tmp_path: Path) -> None:
    with pytest.raises(ScaffoldError, match="Cannot read gateway file"):
        read_gateway_contract(tmp_path / "absent.py", "BookRepository", _MODULE)


def test_signatures_keep_every_parameter_kind_in_order(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod


class BookRepository(ABC):
    @abstractmethod
    async def find(self, key: int, /, title: str = "x", *args: str, limit: int, page: int = 1, **kw: object) -> None:
        ...

    @abstractmethod
    def count(self, *, active: bool) -> int: ...

    @abstractmethod
    def plain(self, a, b=2): ...
"""
    contract = _read(tmp_path, source)
    find, count, plain = contract.methods
    assert find.is_async
    assert [p.text for p in find.params] == [
        "self",
        "key: int",
        "/",
        'title: str = "x"',
        "*args: str",
        "limit: int",
        "page: int = 1",
        "**kw: object",
    ]
    assert find.call_args() == ("ANY", "limit=ANY")
    assert not count.is_async
    assert [p.text for p in count.params] == ["self", "*", "active: bool"]
    assert count.returns == "int"
    assert count.call_args() == ("active=ANY",)
    assert [p.text for p in plain.params] == ["self", "a", "b=2"]
    assert plain.returns is None
    assert plain.call_args() == ("ANY",)


def test_only_abstract_methods_are_read_in_declaration_order(tmp_path: Path) -> None:
    source = """\
import abc
from abc import abstractmethod as abstract


class BookRepository(abc.ABC):
    def helper(self) -> int:
        return 1

    @abstract
    def second(self) -> None: ...

    @abc.abstractmethod
    def first(self) -> None: ...

    async def not_abstract(self) -> None: ...
"""
    assert [m.name for m in _read(tmp_path, source).methods] == ["second", "first"]


def test_a_decorator_named_like_abstractmethod_from_another_module_is_not_abstract(tmp_path: Path) -> None:
    source = """\
from abc import ABC

import mylib


class BookRepository(ABC):
    @mylib.abstractmethod
    def x(self) -> None: ...
"""
    assert _read(tmp_path, source).methods == ()


def test_properties_classmethods_and_staticmethods(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod


class BookRepository(ABC):
    @property
    @abstractmethod
    def size(self) -> int: ...

    @size.setter
    @abstractmethod
    def size(self, value: int) -> None: ...

    @classmethod
    @abstractmethod
    def build(cls, name: str) -> BookRepository: ...

    @staticmethod
    @abstractmethod
    def check(value: str) -> bool: ...
"""
    getter, setter, build, check = _read(tmp_path, source).methods
    assert getter.decorators == ("property",)
    assert getter.access == "property"
    assert setter.decorators == ("size.setter",)
    assert setter.access == "accessor"
    assert build.decorators == ("classmethod",)
    assert build.call_args() == ("ANY",)
    assert check.call_args() == ("ANY",)


def test_imports_cover_the_names_the_signatures_use(tmp_path: Path) -> None:
    source = """\
from __future__ import annotations

import datetime
from abc import ABC, abstractmethod
from collections.abc import Sequence as Seq
from typing import TYPE_CHECKING

from ..book import Book

if TYPE_CHECKING:
    from uuid import UUID

type BookId = int
DEFAULT_LIMIT = 10


class BookRepository(ABC):
    @abstractmethod
    async def find(self, book_id: BookId, at: datetime.date, limit: int = DEFAULT_LIMIT) -> Seq[Book]: ...

    @abstractmethod
    def by_uuid(self, value: UUID) -> Book | None: ...
"""
    contract = _read(tmp_path, source)
    assert set(contract.imports) == {
        ImportSpec(module=_MODULE, name="BookId"),
        ImportSpec(module="datetime"),
        ImportSpec(module=_MODULE, name="DEFAULT_LIMIT"),
        ImportSpec(module="collections.abc", name="Sequence", asname="Seq"),
        ImportSpec(module="demo.domain.model.book.book", name="Book"),
        ImportSpec(module="uuid", name="UUID"),
    }
    assert contract.unresolved_names == ()


def test_unknown_names_are_reported_not_imported(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod
from somewhere import *


class BookRepository(ABC):
    @abstractmethod
    def find(self, value: Mystery) -> list[str]: ...
"""
    contract = _read(tmp_path, source)
    assert contract.imports == ()
    assert contract.unresolved_names == ("Mystery",)


def test_relative_import_above_the_root_is_unresolved(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod

from .......outside import Thing


class BookRepository(ABC):
    @abstractmethod
    def find(self) -> Thing: ...
"""
    assert _read(tmp_path, source).unresolved_names == ("Thing",)


def test_quoted_annotations_are_unquoted_and_literal_values_are_not_names(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod
from typing import Literal

from demo.domain.model.book.book import Book


class BookRepository(ABC):
    @abstractmethod
    def find(self, mode: Literal["fast", "slow"]) -> "Book": ...
"""
    contract = _read(tmp_path, source)
    (method,) = contract.methods
    assert method.returns == "Book"
    assert method.params[1].text == 'mode: Literal["fast", "slow"]'
    assert contract.unresolved_names == ()
    assert set(contract.imports) == {
        ImportSpec(module="typing", name="Literal"),
        ImportSpec(module="demo.domain.model.book.book", name="Book"),
    }


def test_multiline_annotation_is_put_on_one_line(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod


class BookRepository(ABC):
    @abstractmethod
    def find(
        self,
        value: dict[
            str,
            int,
        ],
    ) -> None: ...
"""
    (method,) = _read(tmp_path, source).methods
    assert method.params[1].text == "value: dict[str, int]"


def test_other_base_classes_are_reported(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from demo.domain.model.base import BaseRepository

T = TypeVar("T")


class BookRepository(BaseRepository[T], Generic[T], ABC):
    @abstractmethod
    def find(self) -> None: ...
"""
    assert _read(tmp_path, source).other_bases == ("BaseRepository[T]",)


_TWO_METHODS = """\
from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import date

from demo.domain.model.book.book import Book


class BookRepository(ABC):
    @abstractmethod
    async def get_secret(self, name: str, labels: Mapping[str, str] | None = None) -> str: ...

    @abstractmethod
    async def since(self, day: date) -> list[Book]: ...
"""


def test_each_method_records_the_names_its_signature_uses(tmp_path: Path) -> None:
    first, second = _read(tmp_path, _TWO_METHODS).methods
    assert first.names == ("str", "Mapping")
    assert second.names == ("date", "list", "Book")


def test_imports_for_keeps_only_the_imports_of_the_given_methods(tmp_path: Path) -> None:
    contract = _read(tmp_path, _TWO_METHODS)
    assert contract.imports_for(contract.methods[1:]) == (
        ImportSpec(module="datetime", name="date"),
        ImportSpec(module="demo.domain.model.book.book", name="Book"),
    )
    assert contract.imports_for([]) == ()
    assert set(contract.imports_for(contract.methods)) == set(contract.imports)


def test_alternative_imports_of_one_name_use_the_first(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod

try:
    from typing import Self
except ImportError:
    from typing_extensions import Self


class BookRepository(ABC):
    @abstractmethod
    def copy(self) -> Self: ...
"""
    assert _read(tmp_path, source).imports == (ImportSpec(module="typing", name="Self"),)


def test_an_annotated_module_constant_is_imported_from_the_gateway(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod

PAGE_SIZE: int = 50


class BookRepository(ABC):
    @abstractmethod
    def page(self, size: int = PAGE_SIZE) -> int: ...
"""
    assert _read(tmp_path, source).imports == (ImportSpec(module=_MODULE, name="PAGE_SIZE"),)


def test_a_called_decorator_is_kept_and_does_not_make_a_method_abstract(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod

from demo.tracing import traced


class BookRepository(ABC):
    @traced("find")
    def concrete(self) -> None: ...

    @traced("count")
    @abstractmethod
    def count(self) -> int: ...
"""
    contract = _read(tmp_path, source)
    assert [m.name for m in contract.methods] == ["count"]
    assert contract.methods[0].decorators == ('traced("count")',)
    assert contract.imports == (ImportSpec(module="demo.tracing", name="traced"),)


def test_a_quoted_annotation_that_is_not_an_expression_is_kept_as_written(tmp_path: Path) -> None:
    source = """\
from abc import ABC, abstractmethod


class BookRepository(ABC):
    @abstractmethod
    def find(self) -> "Book[": ...
"""
    (method,) = _read(tmp_path, source).methods
    assert method.returns == '"Book["'
    assert method.names == ()


def test_straight_imports_that_share_a_package_are_all_kept(tmp_path: Path) -> None:
    source = """\
import xml.dom.minidom
import xml.etree.ElementTree
from abc import ABC, abstractmethod


class BookRepository(ABC):
    @abstractmethod
    def parse(self, doc: xml.dom.minidom.Document) -> xml.etree.ElementTree.Element: ...
"""
    assert _read(tmp_path, source).imports == (
        ImportSpec(module="xml.dom.minidom"),
        ImportSpec(module="xml.etree.ElementTree"),
    )


def _gateway_with(signature: str) -> str:
    header = "from abc import ABC, abstractmethod\n\n\nclass BookRepository(ABC):\n    @abstractmethod\n"
    return f"{header}    {signature}: ...\n"


def test_a_null_byte_fails_without_a_line_number(tmp_path: Path) -> None:
    path = tmp_path / "book_repository.py"
    path.write_bytes(b"from abc import ABC\n" + bytes([0]) + b"\nclass BookRepository(ABC): ...\n")
    with pytest.raises(ScaffoldError) as exc:
        read_gateway_contract(path, "BookRepository", _MODULE)
    assert str(exc.value) == "Gateway file 'book_repository.py' is not valid Python."


def test_an_expression_too_deep_for_the_parser_fails_clearly(tmp_path: Path) -> None:
    default = " + ".join(["1"] * 100_000)
    with pytest.raises(ScaffoldError, match="'book_repository.py' has an expression nested too deeply to read"):
        _read(tmp_path, _gateway_with(f"def find(self, x: int = {default}) -> None"))


def test_a_multiline_expression_too_deep_to_copy_fails_clearly(tmp_path: Path) -> None:
    default = " +\n        ".join(["1"] * 900)
    with pytest.raises(ScaffoldError, match="'book_repository.py' has an expression nested too deeply to read"):
        _read(tmp_path, _gateway_with(f"def find(self, x: int = (\n        {default}\n    )) -> None"))


def test_a_deep_expression_the_parser_accepts_on_one_line_is_copied(tmp_path: Path) -> None:
    default = " + ".join(["1"] * 900)
    (method,) = _read(tmp_path, _gateway_with(f"def find(self, x: int = {default}) -> None")).methods
    assert method.params[1].text == f"x: int = {default}"


def test_a_quoted_annotation_with_a_comment_is_copied_without_it(tmp_path: Path) -> None:
    source = _gateway_with('def find(self, x: "int  # trailing", y: int) -> None')
    (method,) = _read(tmp_path, source).methods
    assert [p.text for p in method.params] == ["self", "x: int", "y: int"]


def test_a_quoted_annotation_on_several_lines_is_put_on_one(tmp_path: Path) -> None:
    quote = '"' * 3
    source = _gateway_with(f"def find(self, x: {quote}list[\n        int]{quote}) -> None")
    (method,) = _read(tmp_path, source).methods
    assert method.params[1].text == "x: list[int]"


def test_a_quoted_annotation_on_one_line_keeps_its_spelling(tmp_path: Path) -> None:
    # ast.unparse would write Literal['a'], which ruff format rewrites in the generated project.
    source = _gateway_with("def find(self, x: 'Literal[\"a\"]') -> 'dict[str,int]'")
    (method,) = _read(tmp_path, source).methods
    assert method.params[1].text == 'x: Literal["a"]'
    assert method.returns == "dict[str,int]"


def test_a_gateway_that_uses_the_abcmeta_metaclass_is_read(tmp_path: Path) -> None:
    source = """\
from abc import ABCMeta, abstractmethod


class BookRepository(metaclass=ABCMeta):
    @abstractmethod
    def list_books(self, shelf, labels: list, keys: dict = None) -> str:
        "list the books"
"""
    contract = _read(tmp_path, source)
    (method,) = contract.methods
    assert [p.text for p in method.params] == ["self", "shelf", "labels: list", "keys: dict = None"]
    assert contract.other_bases == ()


@pytest.mark.parametrize(
    ("source", "missing"),
    [
        ("class BookRepository: ...\n", False),
        ("from demo.ports import BookRepository\n", False),
        ("from demo.ports import Repo as BookRepository\n", False),
        ("from demo.ports import *\n", False),
        ("try:\n    from demo.ports import BookRepository\nexcept ImportError: ...\n", False),
        ("BookRepository = object\n", False),
        ("", True),
        ("class BookGateway: ...\n", True),
        ("from demo.ports import BookRepository as Repo\n", True),
        ("def make():\n    class BookRepository: ...\n", True),
    ],
)
def test_missing_class_is_true_only_when_the_name_cannot_be_imported(
    tmp_path: Path, source: str, missing: bool
) -> None:
    assert _read(tmp_path, source).missing_class is missing


@pytest.mark.parametrize(
    ("encoding", "cookie"),
    [
        ("utf-8", ""),
        ("utf-8-sig", ""),
        ("utf-8", "# -*- coding: utf-8 -*-\n"),
        ("latin-1", "# -*- coding: latin-1 -*-\n"),
    ],
)
def test_a_gateway_is_decoded_as_python_decodes_it(tmp_path: Path, encoding: str, cookie: str) -> None:
    source = f"{cookie}{_gateway_with('def find(self, title: str = ' + repr(chr(0xF1)) + ') -> int')}"
    path = tmp_path / "book_repository.py"
    path.write_bytes(source.encode(encoding))
    (method,) = read_gateway_contract(path, "BookRepository", _MODULE).methods
    assert method.params[1].text == f"title: str = '{chr(0xF1)}'"


@pytest.mark.parametrize(
    "content",
    [
        b"# \xf1\nclass BookRepository: ...\n",
        b"import abc\n\n\nclass BookRepository: ...\n# \xf1\n",
        b"# -*- coding: no-such-codec -*-\nclass BookRepository: ...\n",
    ],
    ids=["first line", "later line", "unknown codec"],
)
def test_a_gateway_that_python_cannot_decode_fails_clearly(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "book_repository.py"
    path.write_bytes(content)
    with pytest.raises(ScaffoldError) as exc:
        read_gateway_contract(path, "BookRepository", _MODULE)
    assert str(exc.value) == (
        "Cannot decode gateway file 'book_repository.py': it is not UTF-8, or not in the encoding it declares."
    )


def test_a_generic_method_keeps_its_type_parameters(tmp_path: Path) -> None:
    source = "from demo.model import Book\n" + _gateway_with(
        "def convert[T: Book, *Ts, **P](self, item: T, other: 'T') -> T"
    )
    contract = _read(tmp_path, source)
    (method,) = contract.methods
    assert method.type_params == "[T: Book, *Ts, **P]"
    assert method.names == ("Book",)
    assert contract.unresolved_names == ()


def test_a_method_that_is_not_generic_has_no_type_parameters(tmp_path: Path) -> None:
    (method,) = _read(tmp_path, _gateway_with("def find(self) -> int")).methods
    assert method.type_params == ""


@pytest.mark.parametrize(
    ("default", "names"),
    [
        ("lambda row: row", ()),
        ("lambda row, *rest, **more: (row, rest, more)", ()),
        ("lambda row: KEY", ("KEY",)),
        ("[item for item in ITEMS]", ("ITEMS",)),
        ("(found := KEY)", ("KEY",)),
        ("KEY", ("KEY",)),
    ],
)
def test_names_bound_inside_a_default_need_no_import(tmp_path: Path, default: str, names: tuple[str, ...]) -> None:
    (method,) = _read(tmp_path, _gateway_with(f"def find(self, key={default}) -> int")).methods
    assert method.names == (*names, "int")


_WITH_MEMBERS = """\
from abc import ABC, abstractmethod
from enum import Enum

LIMIT = 5


class BookRepository(ABC):
    class Status(Enum):
        NEW = 1

    PAGE: int = 10
    LIMIT = 20

    def list(self) -> int:
        return 1

    @abstractmethod
    def find({signature}: ...
"""


@pytest.mark.parametrize(
    ("signature", "params", "returns"),
    [
        ("self, n: int = PAGE)", ["n: int = BookRepository.PAGE"], None),
        ("self, n: int = LIMIT * 2)", ["n: int = BookRepository.LIMIT * 2"], None),
        ("self, status: Status) -> list[Status]", ["status: BookRepository.Status"], "list[BookRepository.Status]"),
        ("self, status: 'Status | None')", ["status: BookRepository.Status | None"], None),
        ("self, key=lambda PAGE: PAGE)", ["key=lambda PAGE: PAGE"], None),
        ("self, n: int = 1)", ["n: int = 1"], None),
        ("self, s=f'{PAGE}-x')", ['s=f"{BookRepository.PAGE}-x"'], None),
        ("self, s=f'say \"{PAGE}\"')", ["s=f'say \"{BookRepository.PAGE}\"'"], None),
        ("self, s=f'{PAGE}\\n')", ['s=f"{BookRepository.PAGE}\\n"'], None),
        ('self, s=f"{PAGE}\'")', ['s=f"{BookRepository.PAGE}\'"'], None),
    ],
)
def test_names_from_the_class_body_are_read_through_the_class(
    tmp_path: Path, signature: str, params: list[str], returns: str | None
) -> None:
    contract = _read(tmp_path, _WITH_MEMBERS.replace("{signature}", signature))
    (method,) = contract.methods
    assert [p.text for p in method.params[1:]] == params
    assert method.returns == returns
    assert contract.imports == ()
    assert contract.unresolved_names == ()


def test_a_name_from_the_module_is_imported_when_the_class_does_not_define_it(tmp_path: Path) -> None:
    source = "SIZE = 5\n" + _gateway_with("def find(self, n: int = SIZE) -> int")
    contract = _read(tmp_path, source)
    assert contract.methods[0].params[1].text == "n: int = SIZE"
    assert [spec.name for spec in contract.imports] == ["SIZE"]


_BOOK_IMPORTS = """\
import typing
from collections.abc import Callable
from typing import Annotated, Literal
from typing import Literal as L

from demo.model import Book, Note
"""


@pytest.mark.parametrize(
    ("annotation", "text", "names"),
    [
        ('list["Book"]', "list[Book]", ("list", "Book")),
        ("list['Book']", "list[Book]", ("list", "Book")),
        ('list[" Book "]', "list[Book]", ("list", "Book")),
        ('dict[str, "Book"]', "dict[str, Book]", ("dict", "str", "Book")),
        ('Note["Book"]["Note"]', "Note[Book][Note]", ("Note", "Book", "Note")),
        ('dict["Book", "list[Note]"]', "dict[Book, list[Note]]", ("dict", "Book", "list", "Note")),
        ('tuple["Book", ...]', "tuple[Book, ...]", ("tuple", "Book")),
        ('Callable[["Book"], "Note | None"]', "Callable[[Book], Note | None]", ("Callable", "Book", "Note")),
        ('list["Book"] | None', "list[Book] | None", ("list", "Book")),
        ("\"list['Book']\"", "list[Book]", ("list", "Book")),
        ("dict[str, \"list['Book']\"]", "dict[str, list[Book]]", ("dict", "str", "list", "Book")),
        ('list[\n        "Book"\n    ]', "list[Book]", ("list", "Book")),
        ('dict[\n        str,\n        "Book",\n    ]', "dict[str, Book]", ("dict", "str", "Book")),
        ('"dict[str,int]"', "dict[str,int]", ("dict", "str", "int")),
    ],
)
def test_a_partly_quoted_annotation_is_unquoted(
    tmp_path: Path, annotation: str, text: str, names: tuple[str, ...]
) -> None:
    contract = _read(tmp_path, _BOOK_IMPORTS + _gateway_with(f"def find(self) -> {annotation}"))
    (method,) = contract.methods
    assert method.returns == text
    assert set(method.names) == set(names)
    assert contract.unresolved_names == ()


@pytest.mark.parametrize(
    "annotation",
    [
        'Literal["Book"]',
        'L["Book"]',
        'typing.Literal["Book", "Note"]',
        'list[Literal["Book"]]',
        'Annotated[int, "Book"]',
        'typing.Annotated[int, Doc("Book")]',
        'list["not a type"]',
        'list[""]',
        "list[b'Book']",
    ],
)
def test_a_string_that_is_not_a_type_stays_as_written(tmp_path: Path, annotation: str) -> None:
    source = "from docs import Doc\n" + _BOOK_IMPORTS + _gateway_with(f"def find(self) -> {annotation}")
    (method,) = _read(tmp_path, source).methods
    assert method.returns == annotation
    assert not {"Book", "Note"} & set(method.names)


@pytest.mark.parametrize(
    ("annotation", "text"),
    [
        ('Annotated["Book", "a note"]', 'Annotated[Book, "a note"]'),
        ('Annotated["Book", Doc("Note")]', 'Annotated[Book, Doc("Note")]'),
        ('dict[Literal["a", "b"], "Book"]', 'dict[Literal["a", "b"], Book]'),
        ('Literal[\n        "a",\n        "b",\n    ]', 'Literal["a", "b"]'),
        ("dict[Literal[\"it's\"], 'Book']", 'dict[Literal["it\'s"], Book]'),
        ("dict[Literal['say \"hi\"'], 'Book']", "dict[Literal['say \"hi\"'], Book]"),
    ],
)
def test_strings_left_in_a_rewritten_annotation_have_double_quotes(tmp_path: Path, annotation: str, text: str) -> None:
    # ruff format rewrites 'a' as "a", unless the text has a double quote, so the stub must do the same.
    source = "from docs import Doc\n" + _BOOK_IMPORTS + _gateway_with(f"def find(self) -> {annotation}")
    assert _read(tmp_path, source).methods[0].returns == text


def test_quoted_types_are_unquoted_in_every_part_of_a_signature(tmp_path: Path) -> None:
    source = _BOOK_IMPORTS + _gateway_with(
        'def find[T: "Book"](self, *a: list["Book"], k: list["Note"], **o: dict[str, "Note"]) -> T'
    )
    (method,) = _read(tmp_path, source).methods
    assert method.type_params == "[T: Book]"
    assert [p.text for p in method.params[1:]] == ["*a: list[Book]", "k: list[Note]", "**o: dict[str, Note]"]
    assert {"Book", "Note"} <= set(method.names)


def test_a_quoted_name_that_is_not_known_is_reported(tmp_path: Path) -> None:
    contract = _read(tmp_path, _gateway_with('def find(self) -> list["Mystery"]'))
    assert contract.methods[0].returns == "list[Mystery]"
    assert contract.unresolved_names == ("Mystery",)


@pytest.mark.parametrize(
    "assignment",
    [
        "LOW, HIGH = 1, 2",
        "(LOW, HIGH) = 1, 2",
        "[LOW, HIGH] = 1, 2",
        "LOW, *HIGH = 1, 2",
        "(FIRST, (LOW, HIGH)) = 1, (2, 3)",
        "HIGH = LOW = 1",
    ],
)
def test_every_name_of_an_assignment_is_defined(tmp_path: Path, assignment: str) -> None:
    signature = "def find(self, a: int = LOW, b: int = HIGH) -> int"
    contract = _read(tmp_path, f"{assignment}\n" + _gateway_with(signature))
    assert contract.imports == (ImportSpec(module=_MODULE, name="LOW"), ImportSpec(module=_MODULE, name="HIGH"))
    assert contract.unresolved_names == ()

    in_class = _gateway_with(signature).replace("(ABC):\n", f"(ABC):\n    {assignment}\n\n")
    contract = _read(tmp_path, in_class)
    assert [p.text for p in contract.methods[0].params[1:]] == [
        "a: int = BookRepository.LOW",
        "b: int = BookRepository.HIGH",
    ]
    assert contract.imports == ()
    assert contract.unresolved_names == ()


@pytest.mark.parametrize("assignment", ["LIMITS.high = 1", 'LIMITS["high"] = 1', "LIMITS[high] = 1"])
def test_an_assignment_to_a_part_of_an_object_defines_no_name(tmp_path: Path, assignment: str) -> None:
    source = f"from demo.x import *\n{assignment}\n" + _gateway_with("def find(self, a=LIMITS, b=high) -> int")
    assert _read(tmp_path, source).unresolved_names == ("LIMITS", "high")


@pytest.mark.parametrize(
    ("body", "default", "text", "imports"),
    [
        ("__LIMIT = 10", "__LIMIT", "10", ()),
        ("__LIMIT: int = 10", "__LIMIT", "10", ()),
        ("__LIMIT = 10", "__LIMIT * 2", "10 * 2", ()),
        ("__LIMIT = 1 + 2", "__LIMIT * 2", "(1 + 2) * 2", ()),
        ("__LIMIT = 'all'", "__LIMIT", '"all"', ()),
        ("__LIMIT = SIZE * 2", "__LIMIT", "SIZE * 2", ("SIZE",)),
        ("PAGE = 5\n    __LIMIT = PAGE * 2", "__LIMIT", "BookRepository.PAGE * 2", ()),
        ("__PAGE = 5\n    __LIMIT = __PAGE * 2", "__LIMIT", "5 * 2", ()),
        ("__LIMIT = 10", "(__LIMIT, __LIMIT)", "(10, 10)", ()),
        ("__LIMIT = 10", "lambda __LIMIT: __LIMIT", "lambda __LIMIT: __LIMIT", ()),
    ],
)
def test_a_private_constant_of_the_class_is_written_by_value(
    tmp_path: Path, body: str, default: str, text: str, imports: tuple[str, ...]
) -> None:
    signature = f"def find(self, n={default})"
    source = "SIZE = 5\n" + _gateway_with(signature).replace("(ABC):\n", f"(ABC):\n    {body}\n\n")
    contract = _read(tmp_path, source)
    assert contract.methods[0].params[1].text == f"n={text}"
    assert contract.imports == tuple(ImportSpec(module=_MODULE, name=name) for name in imports)
    assert contract.unresolved_names == ()


@pytest.mark.parametrize(
    "body",
    [
        "__LIMIT, __OTHER = 1, 2",
        "__LIMIT = 1\n    __LIMIT = __LIMIT + 1",
        "__LIMIT = 1\n    __LIMIT += 1",
        "class __LIMIT: ...",
    ],
)
def test_a_private_name_without_one_value_is_read_by_the_name_python_gives_it(tmp_path: Path, body: str) -> None:
    source = _gateway_with("def find(self, n=__LIMIT)").replace("(ABC):\n", f"(ABC):\n    {body}\n\n")
    assert _read(tmp_path, source).methods[0].params[1].text == "n=BookRepository._BookRepository__LIMIT"


def test_private_names_drop_the_leading_underscores_of_the_class(tmp_path: Path) -> None:
    source = _gateway_with("def find(self, n=__LIMIT, d=__doc__, s=_LOW)").replace(
        "BookRepository(ABC):\n", "_Books(ABC):\n    __LIMIT, _LOW = 1, 2\n    __doc__ = 'books'\n\n"
    )
    (method,) = _read(tmp_path, source, "_Books").methods
    assert [p.text for p in method.params[1:]] == ["n=_Books._Books__LIMIT", "d=_Books.__doc__", "s=_Books._LOW"]


def test_two_methods_can_use_the_same_private_constant(tmp_path: Path) -> None:
    signature = "def find(self, n=__STATES): ...\n\n    @abstractmethod\n    def list(self, n=__STATES)"
    source = _gateway_with(signature).replace("(ABC):\n", "(ABC):\n    __STATES = ('new', 'old')\n\n")
    contract = _read(tmp_path, source)
    assert [m.params[1].text for m in contract.methods] == ['n=("new", "old")'] * 2
    assert contract.unresolved_names == ()
