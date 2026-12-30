# ADR-19 — Domain packages, and tests that mirror them

## 1. Context

`src/tessr/` is one flat directory of 40 modules (18 027 lines, 2 681 of them the generated Unicode table)
beside two resource directories, `presets/` and `schema/`; `tests/` is one flat directory of 33 test files
named by verb or by criterion rather than by module, which import helpers from one another 25 times. A reader
cannot tell from the tree which modules form one subject, which may import which, or where the test of a
module is. The configuration schema is kept twice, `schema/tessera-config-6.json` and
`src/tessr/schema/tessera-config-6.json`, held equal by a test.

The requirement (RUL-107): the code's files and folders are arranged per domain (the registries, the agentic
layer, each door and the configuration among the candidates), each domain matched one to one by a folder of
tests, and the rule for arranging code and tests is stated in a decision record.

## 2. Decision

- **The package is a set of domain packages.** `src/tessr/` holds `__init__.py` (the version constants),
  `__main__.py` (`python -m tessr` runs the CLI), one package per domain, and one directory of shipped text,
  `manual/` (ADR-32.2.1; built on 2026-11-20), nothing else. `manual/` holds no Python file and is no domain: it is
  what the help and `tessr explain` read, carried by the wheel as the package's other resources are. The package
  root's `__init__.py` imports nothing from `tessr`, and its `__main__.py` imports from `doors` only:
  the first is loaded by every import of every module, the second is a door. A domain package
  holds modules and the resources they read; its `__init__.py` is empty, so importing a domain imports
  nothing, and every import names its module. A module's file name is unique across the package. A domain
  exists only while it holds a module.
- **Nine domains, in one import order.** A domain imports only the domains listed below it:

  | Domain | Subject | Modules |
  |---|---|---|
  | `engine` | the engine process, its operations and its response bounds | `engine`, `service`, `bounds` |
  | `recovery` | the four red buttons (ADR-13.2): `tessr ledger reset` and its join of the Global registry's histories, `tessr ledger purge`, `tessr setup clear`, and `tessr ledger restore`, a red button with `--now` | `reset`, `join`, `purge`, `clear`, `restore` |
  | `migrations` | form migrations and moves that keep every id | `migrate`, `move` |
  | `citations` | the Citation definition and everything judged from it | `citations`, `identity`, `rollout`, `resolution`, `brief`, `navigation`, `check` |
  | `registries` | a Registry's state: judged trees, the Ledger, Entry states, convergence | `trees`, `history`, `index`, `ledger`, `granted`, `allocator`, `entries`, `adoption`, `converge`, `agents` |
  | `config` | the declaration: parse, validate, name files, propose; its schema and presets | `config`, `wildmatch`, `template`, `detect` |
  | `documents` | a document's bytes read into addressable text | `markdown`, `address`, `forms`, `rows`, `shapes` |
  | `foundation` | what every process shares: errors, git, per-clone state, the wire, and the pinned text functions every reader of a word applies | `errors`, `gitio`, `runtime`, `wire`, `unicode15`, `slug`, `spelling`, `properties`, and `deal`, a copy of the library of contracts |
  | `doors` | the thin clients (ADR-3) | `cli`, `client`, `lsp`, `mcp` |

  `doors` imports `foundation` only, whatever its position in the table: a door is a fresh process per call
  and must not pay for the engine (ADR-3). `documents` imports `foundation` only, and `foundation` imports no other
  domain.
  *Amended* on 2026-12-14 (ADR-30.2.8; decided): **`kb`, a tenth domain, between `documents` and `foundation`**, the
  Knowledge base file read and written as bytes: its members, the view policy, the cut, the README and the archive.
  It imports `foundation` only. `doors` imports `foundation` and `kb`: `tessr kb text` and `tessr kb verify` run
  where no clone is, so no engine can serve them, and `tessr kb export` writes the file in the client's process from
  the graph the engine answers. The engine imports `kb` to serve an import; code that needs a judged tree to serve
  one lives in `engine`, never in `kb`. **What breaks if this is wrong:** a `kb` placed just below `engine` could
  import `citations` and `registries`, and every `tessr kb` command would load them in a door's fresh process.
  *Amended* again on 2026-12-14 (ADR-30.2.5; decided): **`kb` sits between `config` and `documents`, and imports
  `documents` and `foundation`.** The cut of `allow` asks what file a link names, by `documents`' one resolver; a second
  one in `kb` could disagree with it. The residue gate reads words, and needs no parser. `documents` imports
  `foundation` only, so no `tessr kb` command loads `citations` or `registries`. Only `tessr kb export`, which imports
  the resolver when it runs, pays for that domain: about 50 ms on the measuring machine, and none on the CLI's own
  import.
- **One slug, in `foundation`** (ADR-32.2.7). The slug and case folding over the pinned Unicode
  15.0 tables (UG-8.2) are read by `documents`, `config`, `registries`, `citations`, the engine and, for `tessr
  explain`, the command line, a door. They live in `foundation`, as the edit distance does (`spelling`), so a door
  folds a word with the same function `check`, `brief` and the matcher fold it with. A copy in the door would let
  two folds of one word disagree after the next Unicode or policy change, and nothing would test the copy against the
  original. The `Unicode Data` clause of `LICENSE`, which names the tables' file, names its new path in the commit
  that moves it; `tools/unicode15/generate.py` writes it there.
- **One configuration schema.** The schema exists once, at `src/tessr/config/schema/`, the file the
  validator reads; the repository-root `schema/` directory is deleted. Its published coordinate is that
  path at a release tag; a schema version is a new file name, never an edit of a published one.
- **Tests mirror the domains.** `tests/` holds `conftest.py` and one directory per domain, plus exactly
  five others: `system/` (the shipped product as a whole: the repository
  checking itself, installation, locality, the Action, and this layout), `measure/` (the scorers of
  `tools/measure/`), `harness/` (the proofs of the suite's own harness: `tests/conftest.py` and the modules of
  `tests/support/`), `support/` (helpers shared by tests, holding no test) and `fixtures/` (test data by
  subject, unchanged, RUL-71's scope).
  - A test file in `tests/<domain>/` is named `test_<module>.py` or `test_<module>_<aspect>.py`, `<module>`
    a module of that domain: the module whose behaviour the file's tests prove.
  - A test file in `tests/measure/` is named after a script of `tools/measure/` the same way.
  - A test file in `tests/harness/` is named the same way after a module of `tests/support/`, or after
    `conftest` for what `tests/conftest.py` provides (its fixtures and hooks). A test whose subject is the
    harness, the code through which every other test is run and read (the sandbox, the worlds and their
    teardown, the order tests are dealt in, the stacks a hung test writes), lives there and never in
    `system/`.
  - The test files of `tests/system/` are a declared, closed list kept in the layout test; adding one is an
    edit of that list in the same commit.
  - A test file imports no other test file; what two test files share lives in `tests/support/`.
  - Every domain has at least one test file. A module with no test file of its own name is allowed: the
    rule maps every test to its module, not every module to a dedicated file.
- **The layout is a gate, not a convention.** `tests/system/test_layout.py` checks every rule above from the
  tree alone (file names, directory names, `import` statements read by `ast`), so a module added at the
  wrong place, a test homed in no domain, or an import against the order reds the suite.

## 3. Why

- **A domain is a subject a reader can name.** Nine directories of two to nine modules say what the 40
  modules are for; the import order says which way knowledge flows, and the flat directory said neither.
- **The order is the architecture already.** Measured on the tree of 2026-10-28, the 40
  modules' imports, read by `ast` with every function-local import included, form an acyclic graph between
  these nine domains, and `doors` already imports only `foundation`. The gate states a property the code
  has, so it lands green and stops a regression nobody would see in review.
- **The root files import as little as the door may.** Python runs `tessr/__init__.py` before any module of
  the package, so an import there would load its domain into every CLI call, and `__main__.py` is the CLI
  call itself, held to `doors`' one rule.
- **Empty domain `__init__` files keep the door's budget.** The CLI's import closure is a tested contract
  (measured 2026-10-25: 41 ms per call when it loaded the engine); a domain `__init__` that re-exports would
  load its whole domain into every CLI call.
- **The mirror is per directory, as in that other project.** Its core mirrors its source domains in its test
  directories and names its test files by behaviour; it has cross-cutting test directories with no source
  directory (`determinism`, `module`). A per-module file rule would need 17 new test files for modules
  proven today through the verbs that use them; that is new testing, not a layout, and it is not decided
  here.
- **One schema file cannot drift.** Two byte-equal copies need a test to stay equal and a reader to know
  which one is read; the validator's own file is the one that defines validity (UG-15.3).
- **The harness is an instrument, proven apart from the product** *(2026-11-05)*. A red system test says the
  shipped product is wrong; a red harness proof says the instrument every verdict is read through is wrong, so
  every other verdict of that run is suspect, and the one triaging a red run must tell the two apart from the
  path alone. Kept in `system/`, three harness proofs (`test_stacks`, `test_teardown`, `test_sandbox`, found
  2026-11-05) read as product failures, made `system/`'s closed list grow with every harness helper, and named
  no module, so a reader of `tests/support/world.py` could not find its proof. Mirrored, the proof of
  `tests/support/<m>.py` is at `tests/harness/test_<m>.py`, as the proof of a domain module is in its domain's
  directory, and the layout gate checks the name rather than a list.
- **Fixtures stay shared.** Two fixture sets are read by tests of two or more domains (`slugs`: `documents`
  and `config`; `brief`, through its repository builder: `citations`, `engine` and `doors`), and the
  Citation scope's exclusion of `tests/fixtures/**` is ruled (RUL-71).

## 4. Consequences

- **Every import of a moved module names its domain**: `from ..foundation.errors import fail` across
  domains, `from .ledger import ...` within one. The console script is `tessr.doors.cli:main`; the engine
  starts as `python -m tessr.engine.engine`; tests, tools and the Action spawn `python -m tessr`.
- **The build digest covers the whole package** (ADR-3, RUL-68): it is computed over the `tessr` package
  directory, never over the directory of the module that computes it.
- **A measurement is reproduced with the tools of its own commit.** A tool of `tools/measure/` that runs a
  commit's own code speaks the layout of the commit it was written at.
- **A new module is placed by its imports**: the lowest domain that may import everything it imports and
  whose subject it serves. A new domain is a change of this ADR.
- **The agentic layer gets a domain when its first module exists**, not before: the agentic layer
  is named and not specified.
- **Large modules are not split here.** `service.py` (1 517 lines) and `markdown.py` (1 129) move whole.

## 5. Alternatives rejected

- **A domain per door (`mcp/`, `lsp/`, `cli/`).** Each would hold one module, and `lsp/` would mix the door
  (a client process) with `navigation` (engine code reading citations), so the one import rule doors keep
  would stop being a rule about a directory.
- **A `verb` domain.** Most modules implement a verb (`check`, `brief`, `detect`, `converge`, `migrate`,
  `move`, `reset`, `purge`, ...); grouping by verb-ness would separate `check` from the citations it judges
  and put it beside `purge`.
- **An empty `agentic_layer/` now.** A package with no module is dormant plumbing; the layout test refuses
  an empty domain.
- **One test file per module.** See section 3.
- **Harness proofs in `system/`, its definition widened to "the product and its test harness"** (2026-11-05).
  It keeps one closed list for two subjects whose failures mean different things, and maps no proof to
  the helper it proves.
- **Harness proofs in `tests/support/`.** `support/` is what tests import; a test file there would be
  importable as a helper, against the rule that no test file imports another, and the directory would stop
  meaning "holds no test".
- **Domain `__init__` files re-exporting a public surface** (that other project's per-domain module interface).
  Python enforces no visibility, and the re-export would load the domain into every door call.
- **The root `schema/` as the single copy, packed into the wheel by the build.** The tests run from
  `src/`, where that file would be missing, and the validator would need two places to look.
- **Fixtures per domain.** Shared fixtures would sit in an arbitrary one of their domains, and the move
  would rewrite a criterion, two user-guide entries and a ruling's quoted scope for no reader's gain.
- **Splitting `service.py` in the same change.** A file moved and split at once loses git's rename
  detection, and a mechanical move reviewed beside a semantic change hides the latter.

## 6. Acceptance criteria

- AC-136 — Domain packages
- AC-137 — Domains import downward only
- AC-138 — Tests mirror the domains
- AC-139 — One configuration schema
