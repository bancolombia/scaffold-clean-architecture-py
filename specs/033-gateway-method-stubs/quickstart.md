# Quickstart: Validate the Gateway Stubs

## 1. The reproduction from issue #46 (US1, US2)

```bash
scaffold ca --name demo && cd demo
scaffold gm --name book
```

Declare one method in `src/demo/domain/model/book/gateways/book_repository.py`:

```python
from abc import ABC, abstractmethod

from demo.domain.model.book.book import Book


class BookRepository(ABC):
    @abstractmethod
    async def find_all(self) -> list[Book]: ...
```

Then:

```bash
scaffold guc --name get_books --uses book_repository
scaffold gda --type psycopg --gateway book_repository
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy --strict src/ && uv run pytest && scaffold vs
```

Expected: every command passes. On `main` the same steps give 3 mypy errors and 5 failing tests.

## 2. Every adapter type (US1)

Repeat with a gateway that mixes sync and async methods, parameters of every kind, a property and a method with a body, for `--type rest-consumer`, `secrets`, `sqlalchemy` and `generic --name <adapter>`. Check that each adapter has one stub per abstract method (except the adapter's own methods), that the method with a body has none, and that the adapter test has one test per stub.

## 3. Several gateways in one use case (US2)

```bash
scaffold gm --name order
# declare methods in order_repository.py too
scaffold guc --name create_order --uses book_repository,order_repository
```

Both `_Fake...` classes implement their methods, in both generated test files, and each import appears once.

## 4. Error paths (US3)

| Change to the gateway | Expected |
|---|---|
| None; pass `--gateway ../../../../x` or `--uses ../../../../x` | Exit 1, `not found`, the available gateways listed |
| None; pass `--gateway ""`, `--uses ","` or `--uses "book_repository,"` | Exit 1, the empty name reported |
| Rename the file to `BookRepository.py` and pass `BookRepository` | Works as with `book_repository` |
| Rename the class only | Warning: the file has no class `BookRepository` |
| Break the syntax | Exit 1, file and line named, source not printed, nothing written |
| A default of 100000 `+` terms (`x: int = 1 + 1 + ...`) | Exit 1, "nested too deeply", no traceback, nothing written |
| Save it as latin-1, with an accent, and no coding comment | Exit 1, `Cannot decode gateway file` |
| Save it as UTF-8 with a byte order mark | Works |
| Use `-> Money` with no import | Warning naming `Money` |
| Extend `class BookRepository(Base)` | Warning naming `Base` |
| `from mylib.db import AsyncSession`, then `gda --type sqlalchemy` | Exit 1, both modules named, hint to alias it |
| `from mylib.db import AsyncSession as DbSession` | Passes; the adapter imports `DbSession` |

## 5. Scaffold test suites

```bash
uv run pytest
uv run pytest -m e2e --no-cov -k "16_gateway_method_stubs"
uv run ruff check src tests && uv run ruff format --check src tests && uv run mypy src
```
