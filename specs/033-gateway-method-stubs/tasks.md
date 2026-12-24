# Tasks: Stubs for a Gateway's Abstract Methods

**Input**: Design documents from `specs/033-gateway-method-stubs/`

**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅, quickstart.md ✅

**Organization**: Tasks grouped by user story. Test names, docstrings and template comments MUST NOT contain Spec Kit IDs (`T0xx`, `FR-0xx`, `US1`…): `tests/test_source_hygiene.py` rejects them (Principle VIII). The order of the first implementation is recorded in plan.md (Complexity Tracking).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (US1, US2, US3)

---

## Phase 1: Foundational (Blocking Prerequisites)

**Purpose**: Read a gateway and place imports, independent of any template.

- [X] T001 [P] Tests in `tests/core/test_gateway_contract.py`: empty gateway, missing class, parameter kinds and markers in order, `call_args`, abstract detection (alias, `abc` module alias, homonym from another module), property, setter, classmethod and staticmethod, imports (relative, `TYPE_CHECKING`, type alias, constant, aliased, straight), unknown names, star import, relative import above the root, quoted annotation and `Literal`, multi-line annotation, other bases, names per method, `imports_for`, alternative imports, plain imports sharing a package
- [X] T002 [P] Tests in `tests/core/test_import_merge.py`, checked with ruff's isort (`--isolated --select I`, the generated projects' first-party setting) and a test that proves the check rejects unsorted imports: section placement (relative imports last), joining an existing or wrapped statement but not one with an alias, wrapping past 120 characters, duplicates, name clashes (`ImportClashError`), plain imports sharing a package, no import block
- [X] T003 Create `src/scaffold_ca_python/core/gateway_contract.py` (`ImportSpec`, `GatewayParam`, `GatewayMethod`, `GatewayContract`, `read_gateway_contract`)
- [X] T004 Create `src/scaffold_ca_python/core/import_merge.py` (`add_imports`, `ImportClashError`, `LINE_LENGTH = 120`)

---

## Phase 2: User Story 1 - Adapters Implement the Gateway (Priority: P1) 🎯 MVP

**Independent Test**: `uv run pytest tests/core tests/templates/test_shared_templates.py tests/templates/test_generated_code_lint.py tests/commands/test_gateway_method_stubs.py --no-cov`

- [X] T005 [P] [US1] Tests in `tests/core/test_gateway_stubs.py`: wrap at 120 and 121 characters for the signature, the test definition and the call; `async` counted in the length; skip set; property test; setter without a test; required arguments only; staticmethod keeps its first parameter
- [X] T006 [P] [US1] Tests in `tests/templates/test_shared_templates.py` for the `_shared/` group: valid Python, names, `async`, decorators, wrapping, comments only in async stubs, nothing rendered without methods, one test per method
- [X] T007 [US1] Create `src/scaffold_ca_python/core/gateway_stubs.py` (`stub_methods`, `stub_tests`) and `src/scaffold_ca_python/templates/_shared/gateway_stubs.jinja2` (`method_stubs`, `stub_tests`)
- [X] T008 [US1] Call the macros from the 5 adapter templates and their 5 test templates
- [X] T009 [US1] `factory/driven_adapters/base.py`: `adapter_template`, `adapter_test_template`, `helper_methods`, `stub_comments`, `stub_test_fixture`, `stub_test_target`, `add_stub_context`, `stub_imports` (only the stubbed methods' imports, only for the two stub templates; `ANY` only when a test passes an argument); set the class variables in the 5 `da_*.py` factories
- [X] T010 [US1] `commands/_shared.py` `load_gateway_contract`; `commands/generate_driven_adapter.py` loads it into the gateway param and prints the collision note
- [X] T011 [US1] Lint scenario `gateway_methods` in `tests/templates/test_generated_code_lint.py` (all 5 types, a gateway with no-argument methods, a secrets gateway whose skipped method uses its own import) with assertions on signatures, tests and fakes

**Checkpoint**: raw output passes `ruff check` and `ruff format --check`; `test_dry_run_checksum` and `test_dry_run_parity` unchanged.

---

## Phase 3: User Story 2 - Use-Case Fakes (Priority: P1)

- [X] T012 [US2] `factory/simple/use_case_factory.py`: stubs and imports per gateway, imports deduplicated across gateways, both test files; `commands/generate_use_case.py` loads each contract
- [X] T013 [US2] Call `method_stubs` from `use_case/test_use_case.py.jinja2` and `use_case/test_use_case_factory.py.jinja2`
- [X] T014 [US2] Command test with two gateways in `tests/commands/test_gateway_method_stubs.py`

---

## Phase 4: User Story 3 - Failures and Warnings (Priority: P2)

- [X] T015 [US3] Tests in `tests/commands/test_gateway_method_stubs.py`: invalid gateway for `gda` and `guc` (exit 1, file and line, source not echoed, nothing written), non-UTF-8 gateway, unresolved names and other bases warned, class not found, helper collision note, import clash for `gda` and across gateways for `guc` (exit 1, hint, nothing written), aliased import passes
- [X] T016 [US3] `build_with_gateway_stubs` in `commands/_shared.py`, used by `gda` and `guc`

---

## Phase 5: Polish

- [X] T017 e2e scenario 16 in `tests/e2e/test_generated_project_quality.py`: four gateways (one is the issue's), `guc` with two gateways, `sqlalchemy`, `psycopg`, `rest-consumer` and `generic` adapters, then the quality checks
- [X] T018 [P] README (`scaffold guc`, `scaffold gda`, new "Gateway methods" section) and the `--gateway` and `--uses` help texts
- [X] T019 Full suites: `uv run pytest`, `uv run pytest -m e2e --no-cov`, `uv run ruff check src tests`, `uv run ruff format --check src tests`, `uv run mypy src`

---

## Phase 6: Review Fixes

Written test-first. In the red run the tests of new behavior failed; the ones that pin behavior that already worked (the use-case fakes, the parser-limit case that still reads) passed before and after, as they should.

- [X] T020 [P] Tests in `tests/core/test_import_merge.py`: a module that is not valid Python, a comment line inside the block and in a section gap, two statements on one line, a comment on a joined statement (also inside a wrapped one), a `;` after a joined statement; comments around the block and on untouched statements are kept; `ImportBlockError` is a `ScaffoldError`
- [X] T021 `ImportBlockError` in `core/import_merge.py`, raised before any edit
- [X] T022 [P] Tests in `tests/factory/test_module_builder.py`: `add_rendered` with imports (sections, first party), without imports (text kept), the error names the template and nothing is persisted, `overwrite` kept
- [X] T023 `ModuleBuilder.add_rendered(..., imports=())`; remove the copies of the render-then-merge code from `DrivenAdapterFactory` and `UseCaseFactory`; `adapter_template` and `adapter_test_template` replace `adapter_file`
- [X] T024 [P] Per-type factory tests in `tests/factory/driven_adapters/test_gateway_stub_factories.py` (each of the 5 types: stubs, imports, `ANY`, files touched, helper collision, empty contract, valid Python, both templates named) and `tests/factory/simple/test_use_case_factory.py`
- [X] T025 [P] Rendering tests per template group in `tests/templates/test_driven_adapter_templates.py` and `tests/templates/test_use_case_templates.py`: signatures, bodies, helpers kept, comments only in async stubs, one test per stub, empty gateway renders as before
- [X] T026 [P] Parser limits in `tests/core/test_gateway_contract.py`: a null byte, an expression nested too deeply on one line and over several lines, the neighbor case that still reads, quoted annotations with a `#` or a line break; then `read_gateway_contract` turns `RecursionError` into a `ScaffoldError`
- [X] T027 `commands/_shared.py`: `ImportBlockError` exits 1 with a hint to report the template bug; control characters escaped in the base-class warning, which gets a hint; command tests for the three
- [X] T028 [P] Tests in `tests/commands/test_gateway_names.py` for the names in `--gateway` and `--uses`: files named by hand, a path, `__init__`, other capitals, an extension, console markup, a folder, a device name, a file Python can't import, empty and repeated names, and the adapter command that `guc` suggests
- [X] T029 `require_gateway` in `commands/_shared.py`, called by `gda` and `guc`; `find_gateway` compares the name with the files on disk; `_split_uses` in `generate_use_case.py`
- [X] T030 `GatewayContract.missing_class` and its warning, with tests for a class that is defined, imported, assigned, star-imported or absent; a test for gateways with `metaclass=ABCMeta`
- [X] T031 The `sqlalchemy` and `psycopg` class docstrings point to the stubs when there are any, with rendering tests
- [X] T032 [P] Tests in `tests/core/test_gateway_contract.py` for encodings (byte order mark, coding comment, undecodable file), generic methods, names bound inside a default, and names of the class body; a `generic` gateway variant in the lint scenario and in e2e scenario 16
- [X] T033 `_decode`, `GatewayMethod.type_params`, `_free_names` and `_through_class` in `core/gateway_contract.py`; `type_params` in the stub data and the macro
- [X] T034 Full suites again (T019)
- [X] T035 [P] Tests in `tests/core/test_gateway_contract.py` for partly quoted annotations (and strings that are not types: `Literal`, its aliases, `Annotated` metadata), constants assigned together, and private constants with and without a single value; the three cases in the `generic` gateway variant
- [X] T036 `_unquote`, `_unparse`, `_value` and the values of private constants in `core/gateway_contract.py`
- [X] T037 Full suites again (T019)

---

## Dependencies

- Phase 1 blocks everything else.
- US1 and US2 share `gateway_stubs` and the macros (T007).
- US3 needs the commands wired (T010, T012).
- Phase 6 follows Phase 5.
