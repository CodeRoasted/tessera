Status: running

# Epic: Tessera adopts the projects that exist

**Goal.** Find out, on thirty real public projects, why `tessr` fits decision records and little else; count the needs;
design and prototype what would change it. No product code lands: evidence, contracts ready to accept, owner's choices.
Last push due by 2026-12-25 06:30 UTC. Owned files: `studies/adoption/`, this file. Prototypes: `epic/adoption--<name>`.

## Pieces of work

| Piece | State | Branch, commit |
|---|---|---|
| 0. Inventory: what is already ruled, built or postponed | done, `studies/adoption/inventory.md` | epic/adoption |
| 1. Harness, with a selftest that plants faults | done, `studies/adoption/harness/` | epic/adoption |
| 2. Thirty projects chosen, pinned to a commit | done, `studies/adoption/projects.md` | epic/adoption |
| 3. Thirty trials, each in `studies/adoption/trials/<id>/` | done; 360 findings re-sorted blind by a judge, 319 agree, 36 of the 41 others are one letter-case rule | epic/adoption |
| 4. Needs, counted (`needs.md`) | running | epic/adoption |
| 5. Designs, prototypes, second trials | waits for 4 | |
| 6. Contracts (record and criteria), reviewed | waits for 5 | |
| 7. What the tool says when it does not fit | waits for 4 | |
| 8. The owner's page | last | |

## Decisions taken

- Everything is measured with `tessr` built from main `1c8aa0b8` (build `3a7544fe983f`), so the thirty trials compare.
- The replay runs the command the hook runs, on each commit of the project, and records its verdict. No hook is bypassed.
- Evidence that quotes another project's `ADR-84` is refused by this repository's own check (`E-CITE-UNKNOWN`): JSON has
  no comment for `tessr:ignore`. `harness/jsonsafe.py` writes the dash as its JSON escape; the value is unchanged.
  Tables in Markdown write such ids in backticks. This is itself a finding on adoption: data files that quote ids.

## Defects met on the way (each to be reproduced by the judge)

- **Touches the promise.** Two clones take one number for two documents: `adopt` refuses the second, but the hook tells its
  author to run `tessr relink`, which binds the number to the second document (swift-evolution trial).
- **Touches the promise.** After a renumbering, the printed `tessr relink INJT-1 ...` moves an id to another document in
  silence (wstg trial).
- Adoption gives numbers other than those the file names state, unwarned (mastg 124 of 169, asvs 17 of 17).
- The template `#{n} - {title}.md` adopts, then every file is `E-ENTRY-UNBOUND` (ms-terminal).
- A misnamed file, added and removed in one day in 2017, sets the counter 256 numbers too high (swift-evolution).
- `init` installs a hook that refuses the commit `init` asks for, when a number was used twice (jabref).

## Questions for the owner

None yet.

## Next step

Count the needs, then one design piece per need worth it (designer, reviewer, prototype, second trial, judge).
