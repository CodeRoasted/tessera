# Trial: `riscv-isa` (riscv/riscv-isa-manual at `2c955229`)

**Verdict: poor fit.** The manual is one AsciiDoc book whose units are 4256 named rules, `[#norm:addi_op]`: `tessr` can hold
none and read none of the references. One side file does fit, `marchid.md`, a Markdown table of 55 numbered
architecture IDs, but `tessr` numbers its rows by their order and not by the number they state.

## The first ten minutes
`tessr init` asks three questions, 2.5 s with Enter to each. The third is `No folder of documents. Create docs/adr as a
registry of decision records? [Y/n]`. For the book that is nearly right: there is no numbered document. But it does not see
`marchid.md`, does not say that AsciiDoc is not read, and Enter creates a folder the project does not want.

## Decisions on the way
1. **The chapters?** No key fits: neither Markdown nor numbered. The guide does not say so in one place.
2. **`marchid.md`?** `tessr setup declare marchid.md --prefix MARCH --plan` proposes the whole file as one document. The
   row form is written by hand from UG-12.5 and UGD-12. Nothing warns that a bare number in a cell is not read.
3. **Which column is the key?** `Architecture ID` or `Project Name`; both validate. I took the first (see the hazard).
4. **The rule names as declared names (UG-12)?** Tried by hand, with `config/names-variant.toml`:
   - `norm:addi_op` is refused, `E-NAME-SHAPE: it holds ":"`; without `norm:`, 4 of 4256 are longer than 64 characters;
   - names are read in Markdown files only, so `A_acquire_semantics`, tagged in a chapter, `makes 0 citations in 0 files`;
   - `tessr adopt norms.md` with 4252 names ended in `E-ENGINE-LOST` after its 90 s bound, and again with 300. In smaller
     lots it took about 0.6 to 0.7 s a name, on a machine under load 6 to 9.

Configuration tried in the harness: `config/registries.toml`, `marchid.md` keyed by `Architecture ID`. 55 rows adopted.

## The hazard: a row's own number
Today every id equals its cell, `MARCHID-42` is ID 42, because the 55 rows are in order without a hole. In April 2021 they
were not: `635f911c` added ID 22 while 20 and 21 waited in another pull request. Replayed on that tree:

```
$ tessr adopt marchid.md          (at 635f911c)
adopted MARCHID-20	marchid.md#h22
$ tessr adopt marchid.md          (at a5a4b760)
adopted MARCHID-21	marchid.md#h20
adopted MARCHID-22	marchid.md#h21
$ tessr check
✓ 0 findings
```

Three ids then name the wrong core for good, in silence. In the 66 commits of the file such a hole arose twice more, in
its first days of 2018. No commit ever held a duplicate.

Two pull requests that both take 56, merged locally:

| Set-up | Merge | `tessr adopt` and `check` |
|---|---|---|
| without `tessr` | git stops: `CONFLICT` | |
| key `Architecture ID` | merges, since `converge` wrote a union merge for the file | refused: `two rows have one key` |
| key `Project Name` | merges, the same | `adopted MARCHID-56`, `adopted MARCHID-57`, `✓ 0 findings`; both cells say 56 |

## Findings
None: 0 on the tried tree, 0 hidden. `findings.csv.gz` holds its header only.

## Citations: 0 of 2648 read
| Form | Occurrences | Read |
|---|---|---|
| `<<anchor>>`, not a rule | 1932 | 0 |
| `include::file[]` | 443 | 0 |
| `xref:…[]` | 157 | 0 |
| `<<norm:name>>` | 111 | 0 |
| `marchid.md` by path or URL | 3 | 0 |
| relative Markdown link, in `README.md` | 2 | 0 in the graph; `check` does judge them |

No text cites an architecture ID by number, so the one registry has no citer. By hand, `<<norm:nowhere>>`,
`xref:nowhere.adoc[]` and `link:nowhere.adoc[x]` added to a chapter raise nothing; a broken link in `README.md` is refused.
By a script of mine, all 111 `<<norm:…>>` references resolve.

## Replay: 82 commits, 82 passed
`marchid.md` does not change in the window, so nothing was put to the test there. Unseen: three commits whose titles say
they repair references in the manual (`2904d3a5` "broken references", `4e79be8d` "a wrong reference", `b2048dbd` "fix the
mstatus.FS reference"). My script found no reference that began to dangle in the window, though anchors were removed.

By hand on the tip: a deleted row is refused (`E-ENTRY-UNBOUND`); an ID changed from 55 to 60 is refused and names both;
`tessr mint marchid 56` writes `|  |  |  | 56 |  |`, the right number, because the author typed it.

## Needs
| Code | Count | Note |
|---|---|---|
| `named` | 4256 rules | up from 3119 a month before; no number, by design |
| `other-format` | 2200 references | `<<…>>` and `xref:`; blocks no numbered document, since there is none |
| `own-row-number` | 55 rows | right today by luck of order |
| `fork-contributor` | every new ID | requested by pull request from outside |
| `first-minutes` | 1 | "No folder of documents" |

## What would make its maintainers refuse
- Nothing here touches the book. For `marchid.md`, git's own conflict protects better than the wrong key does.

## Not covered
- 59 `<<…>>` that my script does not resolve (generated ids, attribute lines, shift operators) were sampled, not all read.
- `minutes_to_config` was not measured. A merge made on GitHub, which may ignore the union setting, was not tried.
- No copy renamed to `.md` was made: with no numbers, it would adopt nothing (inferred).
