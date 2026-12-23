# Trial: `peps` (python/peps at `d4e9da7d`)

**Verdict: no fit.** The project holds 749 numbered documents in reStructuredText and `tessr` can hold none of them, so an
honest configuration protects nothing. Reading the format would bring the 749 numbers in and still leave nearly every citation unread: the project cites through a role, `` :pep:`8` ``.

## How it was tried
| Name | Tree | Configuration | Role here |
|---|---|---|---|
| main | the project, unchanged | `config/registries.toml`, what `init` drafts | the figures of `result.json` |
| folder | the project, unchanged | `config/folder-variant.toml`: `peps/` declared as Markdown | by hand |
| index | a copy where each commit also holds a generated `peps/index.md`, one row per document | `config/index-variant.toml` | harness |
| renamed | a copy where every `.rst` is named `.md`, bytes unchanged | `config/md-counterfactual.toml` | harness; it isolates the cost of the format |

## The first ten minutes
`tessr init` asks three questions, in 4.4 s with Enter to each:

```
No folder of documents. Create docs/adr as a registry of decision records? [Y/n]
```

- False for a reader: there are 749. It does not say that only `.md` files were looked at.
- Enter at each question leaves a harmless, useless state: an empty `docs/adr`, a commit hook, 0 documents read.
- On the renamed copy the same command says `peps: 749 numbered documents (PEP)`. The extension alone makes the difference.

## Decisions on the way
1. **Can the `.rst` files be a registry?** No. The guide never says it about formats; UG-15.4 says candidates are the `.md`
   files. The refusal is clear: `T6: the template does not end with the literal ".md"`.
2. **Can it run with no registry, only for links?** No: `table has too few entries; expected at least 1 entry`. So a
   configuration "with no document registry" does not exist; the nearest one is `init`'s empty folder.
3. **Can a Markdown index carry the numbers?** Yes. `converge` printed `adopted 749 in peps`. The guide shows a table keyed
   by an id only in its in-depth part (UGD-12).

**The hazard.** `tessr setup declare peps --prefix PEP` succeeds over the `.rst` folder and says nothing of the files it
cannot read. After it lands, `adopt peps/pep-0008.rst` is refused (`not a markdown candidate`), `adopt peps` prints
`nothing to adopt`, and:

```
$ tessr mint peps "A new proposal"
PEP-1	peps/pep-0001.md
```

`peps/pep-0001.rst` already states that number.

## Findings
| Configuration | Total | True | False | What they are |
|---|---|---|---|---|
| main | 0 | 0 | 0 | nothing is read |
| folder | 6 | 0 | 6 | 5 right citations of existing documents, told `next: correct the id`; 1 branch name in a URL |
| index | 1 | 0 | 1 | the same branch name, `PEP-9999-JSON-metadata` |
| renamed | 20 | 0 | 20 | Python generics such as `my_list[int]([])` read as links: an artefact of renaming, not of the project |

Each was read; all 27 are in `findings.csv.gz`.

## Citations: 0 of 5288 read
| Form | Occurrences | Read: main | index | renamed |
|---|---|---|---|---|
| `` :pep:`N` `` | 3543 | 0 | 0 | 0 |
| `` :pep:`text <N>` `` | 173 | 0 | 0 | 0 |
| `PEP N` | 630 | 0 | 0 | 0 |
| `PEP-N` | 6 | 0 | 6 | 2 |
| number in a header field (`Requires:` and others) | 117 | 0 | 0 | 0 |
| URL | 45 | 0 | 0 | 0 |
| file name in CODEOWNERS | 544 | 0 | 0 | 0 |
| file name elsewhere | 230 | 0 | 0 | 0 |

**Is there anything to catch?** I resolved every reference by the site's own rule (`pep_role.py`: the integer before `#`).
None of the 3716 role citations dangles. One `PEP N` in prose does: `peps/pep-0805.rst:1041` cites `PEP 795`, which no file
holds. The other unresolved ones are test fixtures, a branch name and a joke number, 9876.

## Replay: 30 commits
- main: 30 passed, nothing seen. index and renamed: 29 passed, 1 refused, the commit that adds `PEP-853`.
  It is `E-ENTRY-UNREGISTERED`, and its `next:` gives the right number, but needs push rights on the ledger.
- Nothing broke in the window: no role citation dangles at either end, and the prose ones are the same 8.

| Act by hand on the index copy | Result |
|---|---|
| add `pep-0854.rst` and forget the index | seen only if someone writes `PEP-854`; `` :pep:`99999` `` beside it is not seen |
| add its row, `tessr adopt peps/index.md` | right number |
| `tessr mint peps "A new proposal"` | `PEP-8109`: wrong, the series stands at 853. It writes a row and no document |
| rename or delete a cited document | seen through the index's link, `E-LINK-TARGET`; no citer is named |

## Needs
| Code | Count | Note |
|---|---|---|
| `other-format` | 749 documents | alone keeps them all out; proven by the renamed copy, where 749 are adopted |
| `citation-form` | 5282 citations | unread even with the numbers known |
| `outside-number` | every new document | "the next available PEP number not used by a published or in-PR PEP", or a special one |
| `fork-contributor` | every new document | authors work from a fork |
| `first-minutes` | 1 | "No folder of documents" |

## What would make its maintainers refuse
- It reads nothing they write. The index is a second list to maintain; the site already generates one.
- There is little to catch: no role citation is broken today. (The role checks only that its number is an integer.)
- `mint` cannot follow a series with special numbers at its top (`8108`).

## Not covered
- `minutes_to_config` was not measured. Times were taken on a machine under load 13 to 17.
- The 27 section fragments, `` :pep:`1#section` ``, were not resolved. What the project would accept is inferred.
