# Data Model: Stubs for a Gateway's Abstract Methods

All entities are frozen dataclasses in `src/scaffold_ca_python/core/gateway_contract.py`.

## ImportSpec

| Field | Type | Meaning |
|---|---|---|
| `module` | `str` | Absolute module (`demo.domain.model.book.book`, `collections.abc`) |
| `name` | `str \| None` | Imported name; `None` for `import module` |
| `asname` | `str \| None` | Alias, if any |

- `bound_name`: the name the import binds (`asname`, else `name`, else the top package of `module`).
- `is_plain_module`: `import a.b` without an alias. Several of them bind `a` without clashing.

## GatewayParam

| Field | Type | Meaning |
|---|---|---|
| `text` | `str` | Source text, e.g. `item_id: int`, `*tags: str`, `/` or `*` |
| `name` | `str \| None` | Parameter name; `None` for a marker |
| `kind` | `str` | `positional`, `keyword`, `var_positional`, `var_keyword` or `marker` |
| `required` | `bool` | No default, and not `*args` or `**kwargs` |

## GatewayMethod

| Field | Type | Meaning |
|---|---|---|
| `name` | `str` | Method name |
| `is_async` | `bool` | `async def` |
| `decorators` | `tuple[str, ...]` | Source text of each decorator except `abstractmethod` |
| `params` | `tuple[GatewayParam, ...]` | In declaration order, with `/` and `*` markers |
| `returns` | `str \| None` | Return annotation text |
| `names` | `tuple[str, ...]` | Names the decorators, annotations and defaults use, except the ones the method or the class defines |
| `type_params` | `str` | Type parameters with their brackets (`[T]`), or empty |

- `access`: `property`, `accessor` (a `.setter` or `.deleter`) or `call`.
- `call_args()`: `ANY` or `name=ANY` for each required parameter, skipping `self` or `cls`.

## GatewayContract

| Field | Type | Meaning |
|---|---|---|
| `methods` | `tuple[GatewayMethod, ...]` | Abstract methods, in declaration order |
| `imports` | `tuple[ImportSpec, ...]` | Imports all the signatures need |
| `unresolved_names` | `tuple[str, ...]` | Names with no import, no definition and no builtin |
| `other_bases` | `tuple[str, ...]` | Bases other than `ABC`, `Generic[...]` and `Protocol` |
| `missing_class` | `bool` | The gateway module neither defines nor imports the class |

- `imports_for(methods)`: the imports that the signatures of `methods` need.

A contract without methods means "no stubs": it is what an empty gateway, or a file without the gateway class, produces. `missing_class` tells the second case apart.

## Template context

Driven adapters (`DrivenAdapterFactory.add_stub_context`):

| Key | Content |
|---|---|
| `gateway_stubs` | One dict per stubbed method: `name`, `type_params`, `is_async`, `decorators`, `params` (texts), `returns`, `wrap` |
| `gateway_stub_tests` | One dict per test: `name`, `is_async`, `access`, `args`, `wrap_def`, `wrap_call` |
| `stub_comments` | Access-pattern comment lines for async stubs (`sqlalchemy`, `psycopg`) |
| `stub_test_fixture`, `stub_test_target` | Test function parameter and the expression the test calls |

Use cases: each gateway dict gains `stubs` (the same shape as `gateway_stubs`) and `imports`.

## Factory class variables

Each `da_*.py` factory names the two templates its stubs go into:

| Variable | Meaning |
|---|---|
| `adapter_template` | The template of the adapter module that gets the method stubs and their imports |
| `adapter_test_template` | The template of the test module that gets the stub tests and their imports (`ANY` included) |

`stub_imports(ctx, template, *, test)` returns the imports for `template` only when it is one of these two, so no other file of the module gets them.

## Adding imports while rendering

`ModuleBuilder.add_rendered(path, template, ctx, *, overwrite=False, imports=())` renders the template and, when `imports` is not empty, passes the text through `add_imports(source, imports, first_party)` before keeping it. Driven adapters and use cases both go through it.

## Errors

Both are `ScaffoldError`s, raised while building, before anything is persisted.

| Error | Raised by | When |
|---|---|---|
| `ImportClashError` | `add_imports` | A new import binds a name the module already binds to something else |
| `ImportBlockError` | `add_imports`, re-raised by `add_rendered` with the template's name | The rendered module is not valid Python or has no import block; a comment line sits inside the block; a line holds two statements; a statement a name must join has a comment or a `;` |
