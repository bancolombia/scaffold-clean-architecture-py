# Implementation Plan: Stubs for a Gateway's Abstract Methods

**Branch**: `feature/033-gateway-method-stubs` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/033-gateway-method-stubs/spec.md`

## Summary

`gda --gateway` and `guc --uses` read the gateway's abstract methods with `ast` and render one stub per method in the adapter and in the use-case fakes, plus one `NotImplementedError` test per stub in the adapter test. Three new core modules do the work: `gateway_contract` reads the gateway, `gateway_stubs` turns the methods into template data, and `import_merge` adds the imports the stubs need to the rendered import block. The stubs themselves come from two Jinja macros in `templates/_shared/gateway_stubs.jinja2`, which the 12 affected templates import. With an empty gateway the macros render nothing and no import is added, so the output stays byte-identical.

## Technical Context

**Language/Version**: Python 3.13+

**Primary Dependencies**: stdlib `ast` (no new dependency), Jinja2, Typer, Rich

**Storage**: N/A

**Testing**: pytest; generated-code lint test (`tests/templates/test_generated_code_lint.py`) and e2e scenario 16

**Target Platform**: Same as the CLI (Linux, macOS, Windows, CI)

**Project Type**: CLI code-generation tool

**Performance Goals**: N/A (one parse of one small file per gateway)

**Constraints**: Generated files pass ruff (including isort `I` and `F401`) before the CLI formats them, because ruff may be missing in a tool install; empty gateways keep the dry-run baseline; the gateway is never imported (it is user code and may have side effects)

**Scale/Scope**: 3 core modules, 1 macro file, 12 templates, 5 adapter factories, the use-case factory, 2 commands, README

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Clean Architecture | ✅ Pass | Stubs live in the adapter (infrastructure) and in test fakes; the imports they add point inward (domain model and gateway modules) or to the libraries the gateway already uses |
| II. Template-Driven Code Generation | ✅ Pass | Stubs and stub tests are rendered by the macros in `templates/_shared/gateway_stubs.jinja2`; `tests/templates/test_shared_templates.py` covers the new `_shared/` group. Placing the extra imports in the rendered block is an AST-guided edit in `core/import_merge.py`, the same kind of edit `core/wiring_utils.py` already makes to `MISSING_ADAPTERS` (DD-3) |
| III. Full Command Parity | ✅ Pass | No new command, type or flag |
| IV. Python-First Idioms | ✅ Pass | Typed public API, mypy strict, ruff clean |
| V. Test-First Development | ⚠ See note | The tests of new behavior fail on `main` (red run) and pass with the change. The fixes found during review (import clash, unused imports) were written test-first; the first implementation came before its tests (see Complexity Tracking) |
| VI. Developer Experience | ✅ Pass | Every new error has a hint; warnings name what the stubs do not cover; `--dry-run` shows the same tree; `--help` texts updated |
| VII. Git Workflow | ✅ Pass | Branch `feature/033-gateway-method-stubs` |
| VIII. Clean Code & Fast Tests | ✅ Pass | No function above complexity 10 or 5 positional arguments; real `uv` calls only in `tests/e2e/` |

**Constitution Check Result: PASS**, with the process note on Principle V.

*Post-design re-check (after Phase 1)*: PASS.

## Project Structure

### Documentation (this feature)

```text
specs/033-gateway-method-stubs/
├── plan.md
├── research.md
├── data-model.md
├── contracts/
│   └── generated-files.md
├── quickstart.md
├── tasks.md
└── checklists/
    └── requirements.md
```

### Source Code

```text
src/scaffold_ca_python/
├── core/
│   ├── gateway_contract.py        # NEW: read a gateway's abstract methods and the imports they need
│   ├── gateway_stubs.py           # NEW: template data for stubs and stub tests
│   ├── import_merge.py            # NEW: add imports to a rendered import block, isort order
│   └── module_builder.py          # add_rendered takes the imports to add
├── commands/
│   ├── _shared.py                 # load_gateway_contract, build_with_gateway_stubs, require_gateway
│   ├── generate_driven_adapter.py # contract into the gateway param, collision note, --gateway help
│   └── generate_use_case.py       # contract per gateway, --uses help
├── factory/
│   ├── driven_adapters/base.py    # stub context, stub imports per template
│   ├── driven_adapters/da_*.py    # adapter_template, adapter_test_template, helper_methods, stub comments and test fixture per type
│   └── simple/use_case_factory.py # stubs and imports per gateway
└── templates/
    ├── _shared/gateway_stubs.jinja2                     # NEW: method_stubs and stub_tests macros
    ├── driven_adapter/*/<adapter>.py.jinja2             # 5 adapters call method_stubs
    ├── driven_adapter/*/test_<adapter>.py.jinja2        # 5 tests call stub_tests
    └── use_case/test_use_case*.py.jinja2                # 2 fakes call method_stubs

tests/
├── gateway_sources.py                         # NEW: gateways with methods for the tests
├── core/test_gateway_contract.py              # NEW
├── core/test_gateway_stubs.py                 # NEW
├── core/test_import_merge.py                  # NEW
├── commands/test_gateway_method_stubs.py      # NEW
├── commands/test_gateway_names.py             # NEW
├── factory/test_module_builder.py             # add_rendered with imports
├── factory/driven_adapters/test_gateway_stub_factories.py  # NEW: each adapter type's factory
├── factory/simple/test_use_case_factory.py    # fakes with stubs
├── templates/test_shared_templates.py         # NEW
├── templates/test_driven_adapter_templates.py # each adapter type's templates with stubs
├── templates/test_use_case_templates.py       # both fakes with stubs
├── templates/test_generated_code_lint.py      # scenario gateway_methods
└── e2e/test_generated_project_quality.py      # scenario 16
```

**Structure Decision**: Single project. Reading, template data and import placement are separate modules, so each one is tested on its own and the factories only wire them.

## Complexity Tracking

> No code violates the constitution.

Process note (Principle V): the core modules, templates and factory wiring were written before their unit tests. The tests were then written against the behavior in this spec. Run on `main`, the tests of new behavior fail; the ones that pin unchanged output (empty gateway, gateway without its class) pass on both, as they should, and so do the ruff checks of the new lint scenario, because ruff does not see an abstract class being instantiated. Removing each guard in turn makes at least one test fail.

Pre-existing, not caused by this feature and not fixed here: on `main` the secrets adapter's generated test builds `SecretsAdapter()` without its settings (mypy `call-arg`), and the wiring test fails because `SecretsSettings` is not a known wireup dependency. Reproduced on 1.3.1 with an empty gateway. It needs its own issue; the e2e scenario of this feature leaves the secrets adapter out for that reason.

## Design Decisions

### DD-1: Read the gateway with `ast`, never import it

`read_gateway_contract(path, class_name, module)` parses the file and walks the class body. Parameters and annotations keep their source text (`ast.get_source_segment`), so defaults and spelling match the gateway; a segment on several lines, or one with a quoted type or a name of the class, is unparsed onto one line.

**Rationale**: Importing the gateway would run user code inside the CLI and needs the project's dependencies installed (R-1).

### DD-2: Template data in Python, code in Jinja

`gateway_stubs.stub_methods` and `stub_tests` return plain dicts (parameter texts, whether to wrap, call arguments). The macros render the code. Whether to wrap is decided in Python because it needs the exact line length (120, the generated projects' ruff `line-length`).

**Rationale**: Keeps the generated text in templates (Principle II) and the arithmetic in tested Python.

### DD-3: Imports are merged into the rendered block

`add_imports(source, imports, first_party)` keeps every existing statement as written and inserts each new one where ruff's isort would: by section (future, stdlib, third party, first party, local folder for relative imports), straight imports before `from` imports, then by module and member. A `from` import joins an existing statement of the same module unless that statement has an alias (ruff keeps those apart), and a statement longer than 120 characters is wrapped.

**Rationale**: The imports depend on the gateway, so a template cannot list them, and generated files must pass ruff `I` and `F401` before the CLI formats them (R-5). An import line rendered by the template and sorted later by `ruff --fix` would fail the lint test when ruff is not installed.

### DD-4: Only the imports the stubbed signatures use

Each method records the names its signature uses; `GatewayContract.imports_for(methods)` keeps the imports of the methods that get a stub. When two imports bind one name as alternatives (`try`/`except ImportError`, `TYPE_CHECKING`), the first is used; several plain `import a.x` statements are all kept.

**Rationale**: An import used only by a skipped method, or by nothing, fails ruff `F401` in the generated project (found with the issue's reproduction: `ANY` was imported for a stub test with no arguments).

### DD-5: Fail before writing

The gateway name fails first. `find_gateway` compares it with the files on disk and never joins it into a path, so `../x`, `__init__`, other capitals on a case-insensitive file system, a folder, or a device name such as `nul.py` on Windows 10 match nothing. A naming rule (snake_case) was tried and dropped: on 1.3.1, `BookRepository.py`, `_legacy_book.py` and `book__store.py` generate working code, and the rule broke them. The rejected names measured on 1.3.1 (a path, other capitals, `book-store`, `class`) generated code that could not be imported.

An invalid gateway fails in the command before the build, also when an expression is nested deeper than the parser or `ast.unparse` handles (their `RecursionError` becomes a `ScaffoldError` naming the file). An import clash fails during the build, which runs before anything is persisted, as `ImportClashError` (a `ScaffoldError`), caught by `build_with_gateway_stubs` and shown with a hint. Other build errors are unchanged.

`add_imports` edits text that a template rendered, so it refuses any block it can't edit without losing text, as `ImportBlockError`: a module that is not valid Python or has no import block, a comment line inside the block, two statements on one line, or a comment or a `;` on a statement a new name joins. Comments around the block, and on statements it doesn't rewrite, are kept. `ModuleBuilder.add_rendered` adds the template's name to the message, and `build_with_gateway_stubs` shows it with a hint to report the template bug. No user input reaches this path: only a template change can trigger it, and the per-type tests render every template that gets imports.

**Rationale**: Principle VI (errors with a hint) and no half-written module. Failing on a block the merge can't place keeps a template change from silently dropping a comment or a statement.

### DD-7: One rendering path for imports

Driven adapters and use cases add their imports through `ModuleBuilder.add_rendered(..., imports=...)`. Each driven-adapter factory names its `adapter_template` and `adapter_test_template`, and only those two files get the stub imports.

**Rationale**: The first version had the same render-then-merge code in `DrivenAdapterFactory` and `UseCaseFactory`. One path means one place to test, and a template that is renamed without updating its factory fails the per-type tests instead of losing its imports.

### DD-6: The adapter's own methods win

Each factory declares `helper_methods`. A gateway method with one of those names gets no stub and no test, and the command prints a note asking the developer to check that the signatures match.

**Rationale**: Replacing `ping()` or `get_secret()` would remove working code, and two definitions with one name would fail ruff `F811`.
