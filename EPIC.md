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
| 3. Thirty trials, each in `studies/adoption/trials/<id>/` | running | epic/adoption |
| 4. Needs, counted | waits for 3 | |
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

## Questions for the owner

None yet.

## Next step

Run the thirty trials (`trial-brief.md`), three projects an agent; then a judge re-sorts a share of the findings.
