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
| 4. Needs, counted | done, `studies/adoption/needs.md` | epic/adoption |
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

## First: the promise breaks today, on main

Reproduced from nothing by a judge, then again by the lead (`studies/adoption/defects.md`, 1): two clones each add a
document that states number 3. `adopt` refuses the second. The hook then prints `next: tessr relink ADR-3 <second file>`.
Run it, land, `tessr sync`: the number names the second document for good, a citation of the first now reads the second,
and `tessr check` says `0 findings` throughout. `mint` and `adopt` are sound; the wrong advice is `remedy` in
`src/tessr/citations/check.py`. The same happens with no advice at all under the template `{PREFIX}-{n}.md`.
Twelve defects are judged in that file: 10 hold, 1 is conditional, 1 is mostly refuted.

## Questions for the owner

1. **The relink defect above: who repairs it?** It is product code, which this epic does not land. Recommendation: a piece
   of its own, before any adoption work: the hook never proposes `relink` for a file whose text is not the entry's.

## Next step

Count the needs, then one design piece per need worth it (designer, reviewer, prototype, second trial, judge).
