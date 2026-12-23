# multicodec

**Fit: none.** The project is one CSV table of 670 codecs, each with a hexadecimal code its proposer chose, and `tessr`
manages none of it. It does not say so: `init` never mentions the table and offers to create a decision-record folder
the project never asked for.

Commit `78028759`, `tessr` build `3a7544fe983f`. "Inferred" marks what I did not run.

## What `init` said (34 s in the harness, 2 s for the questions)
```
No folder of documents. Create docs/adr as a registry of decision records? [Y/n]
```
- The first sentence is true. The offer is not useful here, and `table.csv` is named nowhere.
- **Enter at every question leaves a valid, green and useless state**: an empty `docs/adr` registry, three git hooks, four
  fetch lines, and `✓ 0 findings`. A newcomer could read that as "my table is checked".

## Is there an honest configuration? No
| Try | Answer |
|---|---|
| `tessr setup declare table.csv --prefix CODEC` | `E-DECLARE-PATH`: "the path is a file, not a folder or a markdown document" |
| a file registry over `table.csv`, by hand | `E-CONFIG-SEMANTIC`: "a file registry's path is not a markdown file" |
| `tessr setup declare table.csv --global` | `E-CONFIG-SOURCE`: declare another registry first |
| a configuration with an empty `[registries]` | `E-CONFIG-SCHEMA`: "expected at least 1 entry" |
| `tessr setup declare . --prefix CODEC --plan` | accepts, over no document at all |

So a repository that wants only its links checked must declare a registry it does not have. For the rest of the trial I
used what `init` drafted, `docs/adr` with no document. It leaves out all 670 codecs.

## Decisions
| Question | Does the guide answer? | How I settled it |
|---|---|---|
| Can a CSV table be a registry? | UG-12 and UG-15 say "markdown file"; no sentence says "not a CSV" | by the refusals |
| Can I run `tessr` for links alone? | No | declared the empty folder |
| Should I accept `docs/adr`? | UG-1.2 says it is offered, not when to decline | accepted, to go on |

If the table were converted to Markdown, rows would be numbered in file order, `CODEC-1` for code `0x00`. Inferred from
the same trial on `slips`, whose coin type 0 became `COIN-1`. A code is hexadecimal, so no counter could state it.

## Findings: 0
None true, none false. `README.md` holds one repository link, `/table.csv`, and it is right.

## Citations
| Form | Example | Occurrences | Read |
|---|---|---|---|
| A code of the table, outside its own cell | `0x2679` in `table.csv:275` | 1, and it names its own row | 0 |
| A link to the table | `](/table.csv)` | 2 (one local, one URL) | 0 as citations; the local one is checked as a link |
| A document of another body | `FIPS 205`, `RFC 9849` | 73 | 0 |
| A specification by URL, in the table | `https://github.com/filecoin-project/…` | 2 | 0 |

No entry cites another entry. `README.md` also writes `0x80` and `0x300000`, which are bounds and not codecs. What this
project cites is other bodies' documents, which `tessr` does not claim to check.

## Replay: 6 commits, 6 passed, 0 refused
All six commits change `table.csv` alone, so `tessr` judged nothing in
them. Caught: nothing. Broken and unseen in the window: nothing, by my recount (670 rows, 670 distinct codes, 670 distinct
names, in ascending order at the tip). First check 3.7 s, warm check 0.4 s.

## By hand on the tip
- A second row with code `0x01` was added: the commit passed in silence. The project's own `validate.py` has a check for it.
- A broken link to `/tables.csv` in `README.md`: refused, `E-LINK-TARGET`, right. This is the one service it can render.
- Mint: there is nothing to mint into but the empty folder. Renaming or deleting a codec row is not seen either.

## Needs
- `no-fit`: `init` should say that it found one table and that it does not manage it.
- `other-format`: 670 entries in CSV.
- `outside-number`: 670 codes chosen by proposers, "first come, first assign", in ranges with a meaning.
- `own-row-number`: 670 rows that state their number in a cell.
- `first-minutes`: `docs/adr` offered with yes as its default.
- `fork-contributor`: step 1 of the README is "Fork this repo"; the six window commits have six authors.

## What would make its maintainers refuse
`validate.py`, 97 lines with no dependency, already refuses duplicate codes, duplicate names, bad order and the private range,
on every pull request. `tessr` would add hooks and ledgers, and check less. Inferred.

## Not covered
A conversion of the table to Markdown was not run, since it would change the file every implementation reads.
