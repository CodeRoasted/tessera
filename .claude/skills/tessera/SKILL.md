---
name: tessera
license: MIT-0
description: "Create, cite and check this repository's numbered documents (Acceptance criteria, Architecture decision records, User cases, Command examples, Knowledge base guide, Rulings, User guide, User guide in depth, Names) through tessr. Use whenever a new entry is needed, before citing an id, and when a tessr command refuses."
---

# Tessera: create, cite and check

## Create
- `tessr mint <registry> "<title>"` prints the new id and the file it wrote: write the document there, then commit that file on your branch.

## Cite
- Write the id in plain prose: `<PREFIX>-<n>` for an entry, `<PREFIX>-<n>.<section>` for a section, the section as `tessr brief <PREFIX>-<n>` lists it.
- An id in backticks or in a code block is an example: it cites nothing, and `tessr check` does not judge it.
- Before you cite, run `tessr brief <id>`. A `did you mean:` line lists candidates, never the answer: brief the one you mean.

## Check and repair
- `tessr check` judges your working tree; `tessr check --tree staged` judges what your commit holds, as the commit hook does.
- Every finding ends with a `next:` line: do what it says, and where it asks, take the route that is true. `tessr fix --plan` shows every finding that has exactly one repair, and `tessr fix` writes them.

## Draft
- Before you mint, adopt, retire, relink or restore anything, make sure you draft, unless the human told you not to: `tessr status` prints `drafting: on`. If it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says.
- While you draft, `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: cite it as printed. The validation gives it its number and rewrites every citation of it.
- Never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add `--now`.
- When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human.

## Ask the human first
- `tessr retire <id>` ends an entry, and its number is never given to another. Only `tessr ledger restore` returns it: drafted like a retirement, or at once with `--now`, a red button.
- `tessr ledger reset` rewrites a declared registry's ledger, and `tessr ledger purge` deletes the ledger of a registry no longer declared: only with `--plan`, and the human decides.
- `tessr draft stop` without `--plan` validates a draft and shares it: only the human runs it. A `next:` line that names `tessr draft stop --digest` is the one `next:` you do not follow.
- Never delete or rename an entry's file to remove or renumber it.

## Declare a name
- Declare a name with `tessr mint lexicon "<name>" [--alias <name>]…`: it binds every name it is given to the next `TERM` number and writes their one row into `docs/lexicon.md`.
- `tessr mint lexicon "<name>" --plan` lists every line the name would cite: read it before you declare the name.

| Registry | Prefix | Title | Storage |
|---|---|---|---|
| `acceptance` | `AC` | Acceptance criteria | `docs/acceptance-criteria.md` |
| `adr` | `ADR` | Architecture decision records | `docs/adr` |
| `cases` | `UC` | User cases | `src/tessr/manual/cases` |
| `examples` | `EX` | Command examples | `src/tessr/manual/examples` |
| `kb-guide` | `KBG` | Knowledge base guide | `docs/kb-guide` |
| `rulings` | `RUL` | Rulings | `docs/rulings.md` |
| `user-guide` | `UG` | User guide | `docs/user-guide` |
| `user-guide-depth` | `UGD` | User guide in depth | `docs/user-guide-depth` |
| `lexicon` | `TERM` | Names | `docs/lexicon.md`, `src/tessr/manual/words.md` |
