# Feature Specification: Generated-Code QA Fixes

**Feature Branch**: `feature/032-generated-code-qa-fixes`

**Created**: 2026-12-02

**Status**: Draft

**Input**: User description: "Fix the QA findings from the Azure DevOps pipeline that installs scaffold-ca-python as a tool and lints the projects it generates"

## Context

An Azure DevOps pipeline installs scaffold-ca-python 1.3.0 as a standalone tool, generates five projects and runs dependency sync, tests, lint and type checks on each. Four of five runs failed:

- **Lint failures (3 runs):** generated adapters and the MCP composition root have unsorted imports or missing blank lines. The templates depend on a post-generation clean-up that only works when the CLI runs from a development environment; in a tool install it silently does nothing. The project's own end-to-end tests run the CLI in-process from the development environment, so they never exercised the real install path.
- **Deprecation warning (all entry-point runs):** generated tests for REST, MCP and agent entry points print a warning that the test client's HTTP library is deprecated in favor of its successor.
- **Unknown gateway (2 runs):** the pipeline payload asked for gateway names that no model had created. The CLI correctly refused, but its message did not say which gateways exist.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Generated Code Is Lint-Clean on Its Own (Priority: P1)

A developer (or a pipeline) generates a project with any combination of commands and options and runs the generated project's lint and format checks. They pass immediately, no matter how the CLI was installed and without any clean-up step after generation.

**Why this priority**: Lint failures break the scaffold's core promise that generated code passes every quality check unedited; they are the majority of the QA failures.

**Independent Test**: Render every code template in every supported variant and lint the raw output with the generated project's lint and format rules; zero findings.

**Acceptance Scenarios**:

1. **Given** a project with a domain gateway, **When** `scaffold gda --type sqlalchemy --gateway book_repository` is run, **Then** the generated repository module passes the generated project's lint and format checks with no fixes applied.
2. **Given** a project, **When** `scaffold gda --type rest-consumer` is run with and without `--gateway`, **Then** the generated adapter module passes lint and format checks in both cases.
3. **Given** a project, **When** `scaffold gep --type mcp --with-resources --with-prompts` (or either flag alone) is run, **Then** the generated composition root passes lint and format checks.
4. **Given** the scaffold's own test suite, **When** a template is changed so that its raw rendering violates the lint or format rules, **Then** a test fails and names the template and variant.

---

### User Story 2 - Clean-Up Works in Every Install Mode (Priority: P1)

A developer installs the CLI as a standalone tool (the documented way) and generates code. The CLI's post-generation import sorting and formatting actually run, and if they ever cannot run, the developer is told so with a command to fix it.

**Why this priority**: The silent no-op is the root cause that let template defects reach users; it also protects user-edited files that the CLI touches (for example, appended tests).

**Independent Test**: Install the built package as an isolated tool, generate code, and confirm formatting ran; separately, simulate the formatter being unavailable and confirm a visible warning with a remediation hint.

**Acceptance Scenarios**:

1. **Given** the CLI installed as an isolated tool, **When** a generate command writes files, **Then** the written files are import-sorted and formatted.
2. **Given** the formatter cannot be executed, **When** a generate command writes files, **Then** the command still succeeds and prints a warning that includes the command to run inside the project to format it.
3. **Given** the formatter runs successfully, **When** a generate command writes files, **Then** no formatter warning is printed.

---

### User Story 3 - End-to-End Tests Mirror Real Installs (Priority: P2)

A maintainer runs the end-to-end suite and it exercises the CLI exactly as users and pipelines do: installed from the built package into an isolated tool environment and invoked as a separate process.

**Why this priority**: Prevents the next install-mode regression from shipping unnoticed; secondary to fixing the defects themselves.

**Independent Test**: Run the end-to-end suite; the installed-tool scenarios build the package once, install it in isolation and pass all quality checks on the projects they generate.

**Acceptance Scenarios**:

1. **Given** the end-to-end suite, **When** it runs, **Then** at least two scenarios generate projects through the installed CLI executable: a REST API with a database adapter bound to a gateway plus an HTTP client adapter, and an MCP server with resources and prompts plus an HTTP client adapter.
2. **Given** the template defects of User Story 1 were still present, **When** those scenarios run, **Then** they fail on lint, reproducing the pipeline findings.
3. **Given** the fixes are in place, **When** those scenarios run, **Then** dependency sync, tests, lint, format, strict type checks and architecture validation all pass.

---

### User Story 4 - Entry-Point Tests Run Without Deprecation Warnings (Priority: P2)

A developer generates a REST, MCP or agent entry point and runs its tests. The output contains no deprecation warning about the test client's HTTP library.

**Why this priority**: The warning does not fail tests, but it appears in every generated entry-point project and signals an outdated dependency.

**Independent Test**: Generate each entry-point type, sync, run tests and confirm the warning is absent.

**Acceptance Scenarios**:

1. **Given** a project, **When** `scaffold gep --type restapi`, `--type mcp` or `--type agent` is run, **Then** the successor HTTP library (`httpx2`) is added to the project's test dependency group.
2. **Given** a generated entry-point project, **When** its tests run, **Then** no test-client deprecation warning is printed and all tests pass.

---

### User Story 5 - Helpful Error for Unknown Gateways (Priority: P3)

A developer (or pipeline) passes a gateway name that does not exist to `scaffold gda --gateway` or `scaffold guc --uses`. The error lists the gateways that do exist and reminds them how gateway names are formed.

**Why this priority**: The CLI already fails correctly; this only shortens diagnosis, as the two failed QA runs showed.

**Independent Test**: Create a model `ledger_entry`, request gateway `ledger_repository`, and check the message lists `ledger_entry_repository`.

**Acceptance Scenarios**:

1. **Given** a project with models `product` and `cart`, **When** `scaffold gda --type psycopg --gateway inventory_repository` is run, **Then** the command exits with code 1 and the message lists `cart_repository` and `product_repository` and states that `scaffold gm --name <model>` creates `<model>_repository`.
2. **Given** a project with no models, **When** a gateway is requested, **Then** the message says there are no gateways yet and suggests `scaffold gm --name <model>`.
3. **Given** `scaffold guc --uses` with one unknown and one existing gateway, **When** the command runs, **Then** it exits with code 1, names the unknown gateway and lists the available ones.

---

### Edge Cases

- A template variant renders an empty optional block (no gateway, no MCP flags) → still lint-clean.
- MCP composition root with only `--with-prompts` → a single, sorted import line.
- The formatter fails on a user-edited file the CLI appended to → generation still succeeds; the warning tells the user how to format manually.
- Several gateways exist → they are listed in alphabetical order.
- A generated project combines all adapter types and an entry point → the shared test configuration file stays valid and lint-clean.
- The installed-tool end-to-end fixture cannot build or install the package (for example, no network) → in CI (the `CI` environment variable is set) those scenarios fail; elsewhere they are reported as skipped with the reason, never as passed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Every code template, rendered in every supported variant, MUST produce output that passes the generated project's lint rules and formatting check without any post-generation fix.
- **FR-002**: The SQLAlchemy repository and REST consumer templates MUST separate third-party and first-party import groups with one blank line and leave two blank lines before the first top-level definition, with and without a gateway.
- **FR-003**: The MCP composition root MUST import all selected entry-point modules from the same package in a single, alphabetically sorted import statement for every combination of `--with-resources` and `--with-prompts`.
- **FR-004**: The scaffold's test suite MUST include a guard that renders every code template in each supported variant and checks the raw output with the generated project's lint and format rules; a template excluded from the guard MUST be listed explicitly with the reason.
- **FR-005**: Existing tests that assert the previous, non-compliant import layout MUST be updated to assert the compliant layout.
- **FR-006**: The CLI MUST ship the formatter it uses for post-generation clean-up as a runtime dependency, at the same minor version that generated projects pin, so the clean-up works in tool, pipx and pip installs.
- **FR-007**: When the post-generation clean-up cannot run, the command MUST still succeed and MUST print a visible warning with the exact command to format the project manually; when it runs, no warning is printed.
- **FR-008**: The end-to-end suite MUST build the package once per session, install it into an isolated tool environment, and run at least the two scenarios of User Story 3 through the installed executable, applying the same quality checks as the existing end-to-end scenarios. If the package cannot be built or installed, the scenarios MUST fail when the `CI` environment variable is set and MUST be skipped with the reason otherwise.
- **FR-009**: `scaffold gep --type restapi`, `--type mcp` and `--type agent` MUST add `httpx2` to the generated project's test dependency group, so generated tests run without the test-client deprecation warning.
- **FR-010**: When `scaffold gda --gateway` or `scaffold guc --uses` references an unknown gateway, the command MUST exit with code 1 and its hint MUST list the available gateways alphabetically and state that `scaffold gm --name <model>` creates `<model>_repository`; with no gateways, the hint MUST suggest creating a model first.
- **FR-011**: Generated file lists MUST NOT change: the dry-run baseline stays identical, and all existing end-to-end scenarios stay green.
- **FR-012**: README MUST state that the CLI bundles the formatter it uses on generated code; CONTRIBUTING MUST describe the template lint guard and the installed-tool end-to-end scenarios.

### Key Entities

- **Template variant**: a template plus the context that selects its optional blocks (gateway present or absent; MCP resource/prompt flags).
- **Installed-tool environment**: an isolated tool installation of the built package, used only by the end-to-end suite.
- **Gateway listing**: the alphabetically sorted names of gateway modules found under the project's domain models, used in error hints.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Re-running the three pipeline cases that failed on lint yields 0 lint findings without manual edits.
- **SC-002**: 100 % of code template variants covered by the guard produce 0 lint and 0 format findings.
- **SC-003**: Tests of generated REST, MCP and agent entry points print 0 test-client deprecation warnings.
- **SC-004**: For the two pipeline payloads that requested nonexistent gateways, the error message names at least one existing gateway, so the correct name can be chosen without inspecting the project.
- **SC-005**: A template change that reintroduces an unsorted import is caught by the default (fast) test suite before release.
- **SC-006**: No previously passing end-to-end scenario regresses.

## Assumptions

- The generated project's lint configuration (rule set, line length, target version) is the reference for "lint-clean"; it is not changed by this feature.
- Bundling the formatter adds one wheel to the CLI install; this cost is accepted to make clean-up reliable.
- The installed-tool end-to-end scenarios may take several minutes; they run only with the end-to-end marker, like the existing scenarios.
- The successor HTTP library is added only to the test group of entry-point projects; the REST consumer adapter keeps its current HTTP client until its own migration issue is addressed.
- Fixing the pipeline payload (wrong gateway names) belongs to the pipeline's repository and is reported separately.

## Clarifications

### Session 2026-12-02

- Q: When the installed-tool end-to-end scenarios cannot build or install the package, should they be skipped or fail? → A: Fail when the `CI` environment variable is set; skip with the reason otherwise (FR-008 and Edge Cases updated).
