# Contract: Generated Stubs

The examples below are real output of the reproduction in issue #46 (`scaffold ca --name demo`, `gm --name book`, one abstract method, `guc --name get_books --uses book_repository`, `gda --type psycopg --gateway book_repository`).

## Input gateway

```python
from abc import ABC, abstractmethod

from demo.domain.model.book.book import Book


class BookRepository(ABC):
    @abstractmethod
    async def find_all(self) -> list[Book]: ...
```

## Adapter (`psycopg_repository.py`)

The import of `Book` joins the first-party section, and the stub follows the template's last method:

```python
from demo.domain.model.book.book import Book
from demo.domain.model.book.gateways.book_repository import BookRepository
from demo.infrastructure.driven_adapters.psycopg.psycopg_config import (
    PsycopgConnectionPool,
)

...

    async def ping(self) -> bool:
        """Lightweight DB connectivity check (SELECT 1)."""
        async with self._pool.connection() as conn, conn.cursor() as cur:
            await cur.execute("SELECT 1")
            return await cur.fetchone() == (1,)

    async def find_all(self) -> list[Book]:
        # async with self._pool.connection() as conn, conn.cursor() as cur:
        #     await cur.execute("SELECT ... WHERE id = %s", (value,))
        raise NotImplementedError
```

## Adapter test (`test_psycopg_adapter.py`)

One test per stub, appended after the template's tests. `ANY` is imported only when a call passes an argument:

```python
async def test_find_all_raises_not_implemented() -> None:
    with pytest.raises(NotImplementedError):
        await PsycopgRepository(MagicMock()).find_all()
```

## Use-case fake (`test_get_books_usecase.py`, and the same in the use-case factory test)

```python
class _FakeBookRepository(BookRepository):
    """Minimal stub of BookRepository for unit tests."""

    async def find_all(self) -> list[Book]:
        raise NotImplementedError
```

## Stub shapes

| Gateway method | Stub | Test body |
|---|---|---|
| `async def find(self, key: int, /, *, deleted: bool = False) -> Book \| None` | same signature, `raise NotImplementedError` | `await adapter.find(ANY)` |
| `def count(self, *tags: str, **filters: str) -> int` | same | `adapter.count()` |
| `async def save(self, items: Sequence[Book], *, batch_size: int) -> None` | same | `await adapter.save(ANY, batch_size=ANY)` |
| `@property` + `def label(self) -> str` | `@property` kept | `_ = adapter.label` |
| `@label.setter` + `def label(self, value: str) -> None` | stub | none (shares the property's test) |
| signature over 120 characters | one parameter per line, trailing comma | call wrapped the same way when over 120 |

The test function's parameter and target depend on the adapter type:

| Type | Test definition | Target |
|---|---|---|
| `generic` | `def test_<m>_raises_not_implemented(adapter: <Name>Adapter)` | `adapter` |
| `rest-consumer` | `(adapter: RestConsumerAdapter)` | `adapter` |
| `secrets` | `(adapter: SecretsAdapter)` | `adapter` |
| `sqlalchemy` | `(sessions: async_sessionmaker[AsyncSession])` | `SQLAlchemyRepository(sessions)` |
| `psycopg` | `()` | `PsycopgRepository(MagicMock())` |

Methods the adapter already has (no stub, no test): `generic` `execute`; `rest-consumer` `__init__`, `get`, `post`; `secrets` `__init__`, `get_secret`, `set_secret`; `sqlalchemy` and `psycopg` `__init__`, `ping`.

## CLI contract

| Situation | Exit | Output |
|---|---|---|
| No gateway file has that exact name | 1 | `Error: Gateway '../x' not found in domain/model/*/gateways/.` / `Hint: Available gateways: book_repository. ...` |
| Python can't import the gateway file | 1 | `Error: Gateway file 'book-store.py' can't be imported: 'book-store' is not a valid Python module name.` / `Hint: Rename the file, for example to snake_case, and run the command again.` |
| `--gateway` is empty | 1 | `Error: --gateway is empty.` / `Hint: Pass a gateway name, or leave --gateway out.` |
| `--uses` is empty or has a stray comma | 1 | `Error: --uses has an empty gateway name.` / `Hint: Separate the names with one comma (...), or leave --uses out.` |
| `--uses` repeats a gateway | 1 | `Error: --uses repeats 'book_repository'.` / `Hint: Pass each gateway once.` |
| Gateway is not valid Python | 1 | `Error: Gateway file 'book_repository.py' is not valid Python (line N).` / `Hint: Fix the gateway file and run the command again.` (no line when the parser gives none, for example a null byte) |
| Gateway nests an expression deeper than the parser handles | 1 | `Error: Gateway file 'book_repository.py' has an expression nested too deeply to read.` and the same hint |
| Gateway is not UTF-8 and declares no encoding, or the wrong one | 1 | `Error: Cannot decode gateway file 'book_repository.py': it is not UTF-8, or not in the encoding it declares.` and the same hint |
| An import clashes with one the generated file has | 1 | `Error: Cannot import 'AsyncSession' from 'mylib.db': the generated file already imports it from 'sqlalchemy.ext.asyncio'.` / `Hint: In the gateway file, import it under another name (...) and run the command again.` |
| A template renders an import block the merge can't edit without dropping text | 1 | `Error: Template '<template>': Line N of the rendered module ...` / `Hint: This is a bug in a scaffold template. Please report it, with the command you ran, at <issues URL>.` |
| The file has no class with the gateway's name | 0 | `⚠ license_manager.py has no class LicenseManager, which the generated files import.` / `Hint: Rename the class or the file so that they match.` |
| Signature uses a name with no import | 0 | `⚠ BookRepository uses names whose import was not found: Money.` / `Hint: Import or define them in the generated files.` |
| Gateway extends another class | 0 | `⚠ BookRepository extends Base: abstract methods inherited from it get no stubs.` / `Hint: Implement them in the generated classes.` |
| Gateway method named like an adapter method | 0 | `The adapter already has 'get_secret', so it gets no stub for VaultRepository.get_secret: check that the signatures match.` |

Nothing is written in the exit-1 cases, and none of them prints a traceback. No message repeats the gateway's source. Control characters in a base class's text are printed escaped (`\x1b`), so a gateway file can't drive the terminal.
