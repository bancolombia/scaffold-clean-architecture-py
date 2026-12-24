# Research: Stubs for a Gateway's Abstract Methods

## R-1: Read the gateway by importing it, or by parsing it?

**Decision**: Parse it with `ast`.

**Why**: Importing runs the gateway module and everything it imports inside the CLI process. The CLI is often installed as a tool (`uv tool install`), without the project's dependencies, so an import such as `from sqlalchemy import ...` in a gateway would fail. Module-level code would also run. `ast` reads the file as data, and `ast.get_source_segment` returns each parameter and annotation exactly as written.

**Rejected**: `importlib` plus `inspect.signature` (side effects, needs the project's environment, and loses the source spelling of defaults and annotations).

## R-2: Which methods are abstract?

**Decision**: A method is abstract when a decorator is the name `abstractmethod`, or an alias of it, imported from `abc`, or an attribute `abstractmethod` on a name bound by `import abc` (also aliased). A decorator called `abstractmethod` that comes from another module is not.

**Why**: These are the spellings `abc` supports. A homonym from another module would otherwise produce stubs for concrete methods.

## R-3: Annotations under `from __future__ import annotations`

**Decision**: The quotes are removed from a type, whether the whole annotation is quoted (`"Book"`) or a part of it (`list["Book"]`). The strings of `Literal[...]` and the metadata of `Annotated[...]` are values: they stay, and are not collected as names. A multi-line annotation is unparsed onto one line, with its strings in double quotes, because `ast.unparse` writes `'a'` and `ruff format` wants `"a"`.

**Why**: Every generated module starts with `from __future__ import annotations`, and ruff `UP037` flags quoted annotations there. Collecting names from the parsed expression, not from the text, keeps `Literal["a"]` from being read as a name `a`. Partly quoted annotations are common next to a `TYPE_CHECKING` import: 3 of the 25 gateways of `bancolombia/devsecops-engine-tools` have one (`List['ContextIac']`).

## R-4: Where the names a signature uses come from

**Decision**: Look each name up in the gateway module: its imports (top level, and inside top-level `if` and `try` blocks, which covers `TYPE_CHECKING` and `except ImportError`), then the names it defines (classes, functions, assignments, `type` aliases), then builtins. Relative imports are resolved against the gateway's dotted module. A name found nowhere is reported.

**Why**: The gateway module is the only place that knows where `Book` or `Sequence` come from. Definitions in the gateway module are imported from it, so a `type BookId = int` keeps working in the adapter.

## R-5: When do the generated files have to be lint-clean?

**Finding**: `tests/templates/test_generated_code_lint.py` generates projects with the CLI's ruff step turned off and requires the raw output to pass `ruff check` and `ruff format --check`. The CLI skips that step when ruff is not available, for example in some tool installs.

**Decision**: Insert each new import in the position ruff's isort would choose, and wrap any line longer than 120 characters the way `ruff format` does (one item per line, trailing comma).

**Rejected**: Rendering the imports at a fixed place in the template and leaving the order to `ruff --fix` (fails when ruff is missing); a separate import block (fails rule `I`).

## R-6: How a stub test calls the method

**Decision**: `ANY` (from `unittest.mock`) for each required positional parameter and `name=ANY` for each required keyword-only parameter; parameters with defaults, `*args` and `**kwargs` are left out. A property is read (`_ = adapter.label`). Async methods are awaited. Setters and deleters get no test of their own.

**Why**: The stub raises before it uses any argument, so placeholders are enough, and `ANY` type-checks against any annotation under `mypy --strict`.

## R-7: Which adapter instance the tests use

**Finding**: The adapter test templates build their adapter in different ways. `generic`, `rest-consumer` and `secrets` have a fixture named `adapter`, `sqlalchemy` has a `sessions` fixture, and `psycopg` builds `PsycopgRepository(MagicMock())`.

**Decision**: Each factory declares the test function's parameter and the target expression (`stub_test_fixture`, `stub_test_target`), and the macro uses them.

## R-8: The secrets adapter on `main`

**Finding**: With an empty gateway on 1.3.1, `gda --type secrets --gateway vault_repository` produces a project where `mypy --strict` reports `call-arg` on `SecretsAdapter()` in the generated test, and `pytest` reports 2 failures (`test_container_creates_successfully`, `test_container_resolves_secrets`) and 2 errors in `test_secrets_adapter`.

**Decision**: Out of scope. The secrets stubs are covered by the lint scenario and the command tests; e2e scenario 16 leaves the secrets adapter out.

## R-9: Limits of the standard library calls the reader relies on

**Finding** (CPython 3.13.14, recursion limit 1000):

| Input | `ast.parse` | `ast.unparse` |
|---|---|---|
| `x = a + a + ...`, 2000 terms | parses | `RecursionError`, already at 500 terms (the smallest size measured) |
| the same, 3000 terms or more | `RecursionError` | not reached |
| 201 nested parentheses | `SyntaxError` ("too many nested parentheses") | not reached |
| a null byte | `SyntaxError` with no line number | not reached |

`RecursionError` is not a `SyntaxError`, so without a guard it reached the user as a traceback. Rich prints the escape character (`\x1b`) of a string as it is, so text copied from the gateway into a warning could send terminal control codes.

**Decision**: `read_gateway_contract` turns `RecursionError`, from the parser or from `ast.unparse`, into a `ScaffoldError` that names the file; the syntax-error message leaves out the line when the parser gives none; the base-class warning escapes control characters. A gateway that size is not a real port, so it is rejected, not read another way.

**Known limit**: the reading time grows with the square of the file's size, because `ast.get_source_segment` splits the source on every call. A gateway with 423 methods took about 3 seconds; the largest of the 25 real ones has 7.

## R-10: Which encoding is the gateway in?

**Finding**: Reading the file as UTF-8 rejected two gateways that Python imports: one with a byte order mark and one with a coding comment.

**Decision**: `tokenize.open`, the standard library function that applies Python's own rule (PEP 263).

## R-11: Names that the gateway class defines

**Finding**: With `def find(self, n: int = LIMIT)` and `LIMIT` in the class body, a stub copied as written fails with `NameError` when the adapter module is imported, which breaks more than the abstract adapter it replaces.

**Decision**: Write those names through the class (`BookRepository.LIMIT`), which every generated file with stubs already imports.

**Private names**: Python renames `__LIMIT` inside a class, so in the adapter `BookRepository.__LIMIT` fails with `AttributeError`, while ruff and mypy accept it. A private constant is written by its value. The other option, `BookRepository._BookRepository__LIMIT`, works but mypy reports it (`attr-defined`), so it is used only when there is no single value to copy: a name assigned twice or together with others, or a nested class.

**Names assigned together**: `LOW, HIGH = 1, 2` defines both names, in the module and in the class body.
