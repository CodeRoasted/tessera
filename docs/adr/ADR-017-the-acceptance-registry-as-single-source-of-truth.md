# ADR-17 — The acceptance registry as single source of truth

## 1. Context

Tessera's acceptance criteria were first written inside the specifications, each specification
section carrying its own predicates. A criterion stated in two places drifts, and a criterion that
reads only beside the specification text cannot be read, tested or briefed on its own.

## 2. Decision

- **The acceptance criteria are a Registry** (RUL-18), prefix `AC`, stored as one file of heading
  rows, `docs/acceptance-criteria.md` (RUL-91), each criterion a row `## AC-<n> — <title>`, minted by
  `tessr mint`.
- **The acceptance registry is the single source of truth** (RUL-94): each criterion's text stands
  alone, fully self-contained. It carries no "specified in" line and cites no Address of any other
  Registry except the names of the Global registry and other criteria; a mention in markdown code is not a Citation.
- **Each criterion has exactly one referencing home** (RUL-98): one list item `- AC-<n> — <title>`,
  with no text below it, in the ADR whose decision it proves, or in the user-guide Entry that
  describes it when no ADR decides it. A postponed criterion's home is always an ADR, since the guide holds nothing
  unbuilt (ADR-24.2.2). Any other document may still cite a criterion in prose;
  `tessr brief AC-<n>` derives every backlink.
- **A criterion is what a test can hold** (RUL-198). What only a published document can meet, such as a measurement on
  one machine, is no criterion: the ADR that sets its budget holds it.
- **Tessera's own documentation lives in Tessera's own registries** (RUL-41), and this repository
  checks itself: every document resolves by path to an Entry id, `tessr check --tree default` exits
  0, and `tessr brief registry` resolves through the Global registry. The dogfood test enforces every rule
  above on the default branch.

## 3. Why

- One statement of each property, in one place, is what lets the specification, the ADRs and the
  guide reference a criterion without restating it, so a change to a criterion changes one row.
- A criterion that stands alone can be read by a tester, an agent or a brief without its context.
- Exactly one home makes the mapping from decision to proof total and checkable: an uncited
  criterion, or one cited twice, is a test failure.
- A project that sells declared, checked documentation must run on it: the repository is the first
  user and the integration test of the registries.

## 4. Consequences

- **The criteria file is long and read row by row**; `brief` and the language server are how a
  reader reaches one.
- **Moving a criterion's home** is one list item moved, in the same commit, which the dogfood test
  keeps exactly-once across every document kind.
- **Findings of the self-migration** are published with their dispositions.

## 5. Alternatives rejected

- **Criteria inside each specification.** Two copies once anything else references them.
- **Criteria citing their specification** ("specified in"). The dependency runs the wrong way: the
  documents reference the criteria, not the other way around.
- **One file per criterion.** Over a hundred short entries read together are a File registry's case.

## 6. Acceptance criteria

- AC-88 — Dogfooding complete
