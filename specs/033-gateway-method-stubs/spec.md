# Feature Specification: Stubs for a Gateway's Abstract Methods

**Feature Branch**: `feature/033-gateway-method-stubs`

**Created**: 2026-12-23

**Status**: Implemented

**Input**: Issue #46: "Generate stubs for a gateway's abstract methods in driven adapters and use-case test fakes"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Adapters Implement the Gateway They Bind To (Priority: P1)

A developer defines the port first: a gateway with abstract methods. Then they run `scaffold gda --type <type> --gateway <gateway>`. The generated adapter implements every abstract method with a stub, so the class can be instantiated, and the project passes its quality checks before anyone edits it.

**Why this priority**: Today the generated adapter is abstract when the gateway has methods. The wiring test fails with `TypeError: Can't instantiate abstract class`, and `mypy --strict` reports errors. Port-first is the workflow the scaffold recommends.

**Independent Test**: Follow the reproduction of issue #46 (`gm book`, one abstract `find_all`, `guc --uses book_repository`, `gda --type psycopg --gateway book_repository`). Then run `ruff check`, `ruff format --check`, `mypy --strict`, `pytest` and `scaffold vs`. All must pass with no manual edits.

**Acceptance Scenarios**:

1. **Given** a gateway with N abstract methods (sync and async, with and without parameters), **When** `gda --gateway` runs for any of `rest-consumer`, `secrets`, `sqlalchemy`, `psycopg` and `generic`, **Then** the adapter has N stubs with the gateway's signatures and the body `raise NotImplementedError`.
2. **Given** the same gateway, **When** the adapter is generated, **Then** its test file has one test per stub, and each test asserts `NotImplementedError`.
3. **Given** the signatures use names imported in the gateway module (`Book`, `Sequence`, `date`), **When** the adapter is generated, **Then** the adapter imports them, and the import block stays sorted the way ruff expects.
4. **Given** a gateway method with the same name as one of the adapter's own methods (`get_secret` in the secrets adapter), **When** the adapter is generated, **Then** the adapter's method is kept, no stub is added for it, and the command asks the developer to check that the signatures match.
5. **Given** an empty gateway, **When** the adapter is generated, **Then** the output is the same as before this feature.

---

### User Story 2 - Use-Case Fakes Can Be Instantiated (Priority: P1)

A developer runs `scaffold guc --uses <gateway>[,<gateway>...]` after declaring methods on the gateways. Each `_Fake<Gateway>` in the use-case test and in the use-case factory test implements the same methods with `raise NotImplementedError`. Each test then overrides only what it needs.

**Why this priority**: The generated use-case tests fail with the same `TypeError` as the adapters.

**Independent Test**: Generate a use case that uses two gateways with methods, then run `mypy --strict` and `pytest` on the project.

**Acceptance Scenarios**:

1. **Given** two gateways with methods, **When** `guc --uses a_repository,b_repository` runs, **Then** both generated test files contain both fakes with all of their stubs, and the imports the stubs need appear once.
2. **Given** empty gateways, **When** `guc --uses` runs, **Then** the output is the same as before this feature.

---

### User Story 3 - Clear Failures and Warnings (Priority: P2)

When the scaffold cannot read a gateway, or cannot cover all of it, the developer learns it from the command, with a hint, and not from a traceback or a failing check later.

**Why this priority**: Stubs are generated from code the developer wrote. A clear message, given at once, is what makes the feature safe to rely on.

**Independent Test**: Run `gda --gateway` and `guc --uses` against gateways that are invalid Python, not UTF-8, extend another base class, use an unknown name, or import a name the adapter template already imports from somewhere else.

**Acceptance Scenarios**:

1. **Given** a gateway file that is not valid Python, **When** `gda --gateway` or `guc --uses` runs, **Then** it exits with code 1, names the file and the line, gives a hint, writes nothing, and does not print the file's source.
2. **Given** a gateway file that is not UTF-8 and does not declare its encoding, **When** the command runs, **Then** it exits with code 1 and names the file.
3. **Given** a signature that uses a name with no import in the gateway module, **When** the command runs, **Then** it warns and names the name.
4. **Given** a gateway that extends a class other than `ABC`, `Generic` or `Protocol`, **When** the command runs, **Then** it warns that inherited abstract methods get no stubs.
5. **Given** a gateway that imports a name the generated file already imports from another module (`AsyncSession` in the sqlalchemy adapter), **When** the command runs, **Then** it exits with code 1, names both modules, hints at an alias, and writes nothing.

---

### Edge Cases

- The gateway file has no class with the gateway's name: no stubs, and a warning, because the generated import fails. No warning when the file imports that name, or has a star import.
- A method has a body (no `@abstractmethod`): no stub.
- A decorator named `abstractmethod` comes from a module other than `abc`: the method is not abstract.
- `abstractmethod` is imported under an alias, or used as `abc.abstractmethod` with `abc` aliased: the method is abstract.
- Positional-only (`/`) and keyword-only (`*`) markers, `*args`, `**kwargs` and defaults: kept as written.
- An abstract property: a stub with `@property` and a test that reads the attribute. An abstract setter or deleter: a stub, but no test of its own.
- A signature longer than 120 characters: wrapped one parameter per line with a trailing comma, as `ruff format` writes it.
- A multi-line annotation in the gateway: put on one line.
- A quoted type, also inside an annotation (`"Book"`, `list["Book"]`): unquoted, because the generated files use `from __future__ import annotations`. The strings of `Literal[...]` and the metadata of `Annotated[...]` are values, not types, so they stay. A quoted annotation with a `#` or a line break inside the quotes is unparsed onto one line, so the comment is not copied into the signature.
- A gateway file with a byte order mark, or with a coding comment (`# -*- coding: latin-1 -*-`): decoded as Python decodes it.
- A generic method (`def convert[T](...)`): the stub keeps `[T]`, and `T` needs no import.
- A name bound inside a default (`key=lambda row: row`): not reported as missing.
- A constant, nested class or type alias of the gateway class used in a signature: read through the class (`BookRepository.PAGE_SIZE`), because a stub's default is evaluated outside the gateway class. Method names don't count: with `def list(self)` in the class, `list[Book]` still means the builtin.
- A private constant of the gateway class (`n: int = __LIMIT`): written by its value, because no other class can read the name. Without a single value (`__LOW, __HIGH = 1, 2`) it is written as `BookRepository._BookRepository__LOW`, which works and which mypy reports.
- Constants assigned together (`LOW, HIGH = 1, 2`): each one counts as defined.
- `@overload` variants: each one gets its stub, and they share one test.
- An expression nested deeper than Python's parser, or `ast.unparse`, handles (thousands of `+` terms in a default): the command exits 1 and names the file, without a traceback.
- A null byte in the gateway: the parser gives no line, so the message names only the file.
- A gateway file named by hand (`BookRepository.py`, `_legacy_book.py`, `book__store.py`): accepted, as on 1.3.1.
- A gateway name that is a path (`../../x`), `__init__`, or has other capitals than the file: not found.
- A gateway file that Python can't import (`book-store.py`, `class.py`): rejected, with a hint to rename it.
- An empty `--gateway` or `--uses`, a stray comma, or a gateway repeated in `--uses`: rejected. Spaces around the commas are fine.
- A folder named `x.py`, or a device name on Windows 10 (`nul.py` exists in every folder there): not found.
- A gateway that uses `metaclass=ABCMeta`, untyped parameters or a docstring as the method body: read like any other.
- Relative imports in the gateway: resolved to absolute modules. One that goes above the package root: reported as unresolved.
- Imports under `if TYPE_CHECKING:` or in `try`/`except ImportError`: found. When a name is imported twice as alternatives, the first import is used.
- `import a.b` and `import a.c` both bind `a`: both are kept, without a clash.
- No stub takes an argument: the adapter test does not import `unittest.mock.ANY`.
- A gateway method that is skipped because the adapter already has it: the imports only its signature uses are not added.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: `gda --gateway` and `guc --uses` MUST read the gateway's abstract methods from its source file without importing it.
- **FR-002**: A method is abstract when it is decorated with `abstractmethod` imported from `abc` (also under an alias) or with `<abc module alias>.abstractmethod`.
- **FR-003**: Each stub MUST keep the method's name, type parameters, decorators (except `abstractmethod`), parameters, defaults, annotations, return annotation and `async`, in declaration order, with the body `raise NotImplementedError`.
- **FR-004**: The `sqlalchemy` and `psycopg` async stubs MUST start with a two-line comment that shows that adapter's access pattern (session; pool connection with `%s` parameters). Sync stubs and properties get no comment.
- **FR-005**: The adapter's own methods MUST be kept: `execute` (generic); `__init__`, `get`, `post` (rest-consumer); `__init__`, `get_secret`, `set_secret` (secrets); `__init__`, `ping` (sqlalchemy, psycopg). A gateway method with one of these names gets no stub and no test, and the command prints a note naming it.
- **FR-006**: Each adapter test file MUST get one `test_<method>_raises_not_implemented` per stubbed method (properties included, setters and deleters excluded). The test calls the method with `ANY` for every required argument, awaiting it when it is async.
- **FR-007**: The generated files MUST import the names the stubbed signatures use. The imports come from the gateway module: what it imports, and what it defines (constants, type aliases). New imports go into the template's import block in the order ruff's isort rules expect. Imports needed only by skipped methods MUST NOT be added.
- **FR-008**: `ANY` MUST be imported in an adapter test only when a stub test passes an argument.
- **FR-009**: With an empty gateway, every generated file MUST be byte-identical to the output before this feature (`tests/factory/fixtures/dry_run_baseline.json` does not change).
- **FR-010**: An unreadable or invalid gateway file MUST make the command exit with code 1 before anything is written. The message names the file (and the line for a syntax error) and never repeats the file's content.
- **FR-011**: A name used in a signature that the gateway module neither imports nor defines, and that is not a builtin, MUST be reported as a warning.
- **FR-012**: Base classes other than `ABC`, `Generic[...]` and `Protocol` MUST be reported as a warning, because their abstract methods are not read.
- **FR-013**: A new import that binds a name the generated file already binds to something else MUST make the command exit with code 1 before anything is written. The message names both modules, and the hint suggests an alias.
- **FR-014**: The README and the `--gateway` and `--uses` help texts MUST describe the stubs and their limits.
- **FR-015**: Adding imports to a rendered module MUST fail, naming the template and the line, instead of dropping or rewriting text it can't place: a module that is not valid Python or has no import block, a comment line inside the import block, two statements on one line, and a comment or a `;` on a statement a new name joins. The command exits 1 before anything is written, with a hint to report the template bug.
- **FR-016**: Text from the gateway file that a warning repeats MUST be printed with its control characters escaped.
- **FR-017**: The value of `--gateway` and each name in `--uses` MUST be the exact name of a regular file in `domain/model/*/gateways/`, in any naming style that Python can import. It is compared with the files on disk and never joined into a path. Any other value exits 1 with a hint. A name that generated working code on 1.3.1 MUST keep working.
- **FR-018**: An empty `--gateway`, an empty name in `--uses` and a repeated name in `--uses` MUST exit 1 with a hint, before anything is written.
- **FR-019**: A gateway file that neither defines nor imports the class the generated files import MUST be reported as a warning.
- **FR-020**: The gateway file MUST be decoded as Python decodes it, so a gateway that Python imports is never rejected for its encoding.
- **FR-021**: A stub MUST NOT use a name that only exists in the gateway's class body: it is written as an attribute of the class, or by its value when it is a private constant.
- **FR-022**: A type quoted inside an annotation MUST be unquoted and its names imported like any other name of the signature.

### Key Entities *(include if feature involves data)*

- **Gateway contract**: what a generator needs to implement a gateway. It holds the abstract methods, the imports their signatures need, the names with no known import, and the base classes that are not read.
- **Gateway method**: name, `async`, decorators, parameters (text, name, kind, required) and return annotation as written in the gateway, plus the names the signature uses.
- **Import spec**: one imported name (`from module import name as alias`) or module (`import module as alias`).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The reproduction in issue #46 ends with `ruff check`, `ruff format --check`, `mypy --strict`, `pytest` and `scaffold vs` passing with no manual edits. On `main` the same steps give 3 mypy errors and 5 failing tests.
- **SC-002**: For each of the five adapter types, a gateway with N abstract methods produces N stubs and N tests (minus the methods the adapter already has).
- **SC-003**: The raw generated output, before the CLI runs ruff, passes `ruff check` and `ruff format --check` for every adapter type with gateway methods.
- **SC-004**: With empty gateways, the dry-run checksum baseline is unchanged.
- **SC-005**: No invalid gateway, including one nested too deeply to parse, produces a traceback, and no error message contains the gateway's source.

## Assumptions

- Only the gateway class itself is read. Abstract methods inherited from another base class are out of scope and are warned about.
- Stubs are written once. Methods added to the gateway later are added by hand (out of scope in the issue).
- The secrets adapter's generated test and wiring fail on `main` even with an empty gateway (`SecretsAdapter()` is built without its settings, and `SecretsSettings` is not a known wireup dependency). This is not caused by this feature and is not fixed here. The secrets adapter is covered by the lint scenario, and left out of the e2e scenario.
- A generic gateway class (`class Repo[T](ABC)`) is out of scope: the adapter templates inherit from it without type arguments. The command warns that `T` was not found, except when it is a module-level `TypeVar` (`Generic[T]`).
- `@abc.abstractproperty` (deprecated since Python 3.3) and a gateway class declared inside an `if` get no stubs and no warning.
- A signature type with the same name as the generated class (`BookAdapter`) is not detected; ruff `F811` reports it in the generated project.
- A default with a name the gateway module gets from a star import is warned about, and the generated files can't be imported until the name is added.
- An `async def` gateway method with a `yield` in its body (an async generator) gets an `async def` stub without one, so mypy reports the return type until the method is written.
- An abstract `__init__` gets a stub, and the generated tests, which build the class without arguments, fail as they do without the stub.

## Clarifications

### Session 2026-12-23

- Q: How to handle signature types that cannot be resolved from the gateway module? → A: Import the names the stubbed signatures use, taken from the gateway module's imports and definitions, resolving relative imports. Copying all of the module's imports as-is (the issue's proposed default) would leave unused imports, which fail ruff `F401` in the generated project. Names with no import are warned about (FR-007, FR-011).
- Q: What to do with non-abstract gateway methods? → A: Ignore them; only abstract methods get stubs (the issue's default).
- Q: Should `scaffold vs` warn when an adapter misses a gateway method? → A: Not in this feature (the issue's default).
