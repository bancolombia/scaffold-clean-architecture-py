"""Gateway files with abstract methods, written over the empty gateways that ``scaffold gm`` creates."""

from __future__ import annotations

from pathlib import Path

from scaffold_ca_python.core.gateway_contract import GatewayContract, read_gateway_contract
from scaffold_ca_python.core.name_utils import to_pascal_case

_GATEWAY = '''\
"""{cls} gateway."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import date

from {pkg}.domain.model.{model}.{model} import {cls}


class {cls}Repository(ABC):
    """Repository contract for {cls}."""

    @abstractmethod
    async def find_all(self) -> list[{cls}]: ...

    @abstractmethod
    async def find_by_id(self, item_id: int, /, *, include_deleted: bool = False) -> {cls} | None: ...

    @abstractmethod
    def count(self, since: date | None = None, *tags: str, **filters: str) -> int: ...

    @abstractmethod
    async def save_many(self, items: Sequence[{cls}], *, batch_size: int) -> None: ...

    @abstractmethod
    async def find_by_title_and_author_with_a_long_name(
        self, title: str, author_name: str, published_after: date | None = None
    ) -> Sequence[{cls}]: ...

    @property
    @abstractmethod
    def label(self) -> str: ...

    def describe(self) -> str:
        return "not abstract, so no stub"
'''

# get_secret is also a method of the secrets adapter, so it gets no stub, and Mapping, which only its
# signature uses, must not be imported into the adapter.
_SECRETS_GATEWAY = '''\
"""{cls} gateway."""

from abc import ABC, abstractmethod
from collections.abc import Mapping


class {cls}Repository(ABC):
    """Repository contract for {cls}."""

    @abstractmethod
    async def get_secret(self, secret_name: str, labels: Mapping[str, str] | None = None) -> str: ...

    @abstractmethod
    async def rotate(self, secret_name: str) -> None: ...
'''

# The gateway from the issue's reproduction: no stub takes an argument, so the adapter test needs no ANY.
_MINIMAL_GATEWAY = '''\
"""{cls} gateway."""

from abc import ABC, abstractmethod

from {pkg}.domain.model.{model}.{model} import {cls}


class {cls}Repository(ABC):
    @abstractmethod
    async def find_all(self) -> list[{cls}]: ...
'''

# Signatures that need more than imported names: type parameters, overloads, a lambda default, constants and a
# type that the class itself defines, a constant assigned with another one, and a partly quoted annotation.
_GENERIC_GATEWAY = '''\
"""{cls} gateway."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from enum import Enum
from typing import Literal, overload

from {pkg}.domain.model.{model}.{model} import {cls}

FIRST_PAGE, LAST_PAGE = 1, 99


class {cls}Repository(ABC):
    PAGE_SIZE = 10
    __RETRIES = 3

    class Order(Enum):
        TITLE = 1

    @abstractmethod
    def page(self, order: Order, size: int = PAGE_SIZE) -> list[{cls}]: ...

    @abstractmethod
    def convert[T](self, to: Callable[[{cls}], T]) -> list[T]: ...

    @overload
    @abstractmethod
    def find(self, key: int) -> {cls}: ...

    @overload
    @abstractmethod
    def find(self, key: str) -> list[{cls}]: ...

    @abstractmethod
    def find(self, key: int | str) -> {cls} | list[{cls}]: ...

    @abstractmethod
    def by_state(self, last: int = LAST_PAGE) -> dict[Literal["new", "old"], "{cls}"]: ...

    @abstractmethod
    async def reload(self, retries: int = __RETRIES) -> list["{cls}"]: ...

    @abstractmethod
    def ordered(self, by: Callable[[{cls}], int] = lambda item: 0) -> list[{cls}]: ...
'''

_VARIANTS = {
    "full": _GATEWAY,
    "secrets": _SECRETS_GATEWAY,
    "minimal": _MINIMAL_GATEWAY,
    "generic": _GENERIC_GATEWAY,
}

# For template and factory tests: an async method with an argument, a sync one without, and one whose
# signature is too long for one line.
STUB_GATEWAY = '''\
"""Book gateway."""

from abc import ABC, abstractmethod
from datetime import date

from {pkg}.domain.model.book.book import Book


class BookRepository(ABC):
    @abstractmethod
    async def find_by_id(self, item_id: int) -> Book | None: ...

    @abstractmethod
    def count(self) -> int: ...

    @abstractmethod
    async def find_published_between_dates_for_a_long_report(
        self, published_after: date, published_before: date
    ) -> list[Book]: ...
'''

STUB_SIGNATURES = (
    "    async def find_by_id(self, item_id: int) -> Book | None:",
    "    def count(self) -> int:\n        raise NotImplementedError",
    "    async def find_published_between_dates_for_a_long_report(\n"
    "        self,\n"
    "        published_after: date,\n"
    "        published_before: date,\n"
    "    ) -> list[Book]:",
)
"""How the stubs of ``STUB_GATEWAY`` are written in an adapter class."""


def read_contract(directory: Path, *, pkg: str = "ms_demo", extra_methods: str = "") -> GatewayContract:
    """Write ``STUB_GATEWAY`` (plus *extra_methods*, written as class members) to *directory* and read it."""
    path = directory / "book_repository.py"
    path.write_text(STUB_GATEWAY.format(pkg=pkg) + extra_methods, encoding="utf-8")
    return read_gateway_contract(path, "BookRepository", f"{pkg}.domain.model.book.gateways.book_repository")


def write_gateway(project: Path, model: str, *, variant: str = "full") -> Path:
    """Replace the gateway of *model* with one that declares abstract methods; return its path."""
    pkgs = [p for p in (project / "src").iterdir() if p.is_dir() and p.name != "tests"]
    assert len(pkgs) == 1, pkgs
    pkg = pkgs[0]
    path = pkg / "domain" / "model" / model / "gateways" / f"{model}_repository.py"
    source = _VARIANTS[variant].format(cls=to_pascal_case(model), model=model, pkg=pkg.name)
    path.write_text(source, encoding="utf-8")
    return path
