# slips (SatoshiLabs Improvement Proposals)

**Fit: usable.** For the 23 proposal files `tessr` is right almost by Enter, and it can address them, link them and stop
the loss of one. For what the project does every day, which is to register coin types, it does nothing: 1,505 rows of
`slip-0044.md` cannot be managed beside the proposals, and alone they get ids that contradict their own numbers.

Commit `465d3434`, `tessr` build `3a7544fe983f`. "Inferred" marks what I did not run.

## What `init` said (68 s in the harness, 10 s for the questions and the draft)
- It found the root folder, the prefix `SLIP` and the name `slip-{n:04}.md` alone; 23 adopted, `slip-0000.md` excluded.
- It drafted `check_links = false` and said "links not judged". No link of these files is broken: with links judged, the
  check adds no finding. The source confirms a fixed rule: a registry at the root gets it "whatever its links".
- It opened with "the registries declared above give 160 findings", but no registry had been named above that line. The
  person learns what is declared only after answering. No question asked for the key, prefix or title: `Slip` is the title.
- It did not mention the 1,505 rows of `slip-0044.md`.
- **Enter at every question leaves a good, green state**: 23 adopted, 160 findings kept as debt, none of them real.

## Decisions
| Question | Does the guide answer? | How I settled it |
|---|---|---|
| Which folder, prefix, file name | Not needed, `init` drafts them | kept |
| Judge the links? | UG-15.3 names the key, not why the draft turns it off | removed the key, checked: no finding |
| `SLIP-9999` in 155 lines of test data | UG-2.2, "exclude: fixtures" | excluded two files |
| `SLIP-9999` in a published text | UG-8.7: a directive or a code span | debt, since either edits a Final document |
| `SLIP-0018` and `SLIP-0026`, reserved with no document | No | `README.md` as debt |
| Coin types as rows | UG-12 and UGD-12 say how; the overlap is found by refusal | left out |

## Findings: 160, all false
| Cause | Count | Shown under my configuration |
|---|---|---|
| Placeholder `SLIP-9999` in `slip-0027/` test data | 155 | no, excluded |
| The same placeholder in `slip-0021.md` | 3 | debt |
| Numbers reserved on purpose, in `README.md` | 2 | debt |

`README.md` as debt has a price: it is the index, and its broken links then block nothing. Deleting `slip-0010.md` was
refused for the lost file, while the dead link in the index was only "adds 1 finding to the debt".

## Citations (a document naming itself left out)
| Form | Example | Occurrences | Read |
|---|---|---|---|
| Token | `SLIP-0010` | 85 | 82 |
| Token with a space | `SLIP 21` | 43 | 0 |
| GitHub URL | `https://github.com/satoshilabs/slips/blob/master/slip-0010.md` | 41 | 0 |
| Relative link | `](slip-0011.md)` | 28 | 4 |
| File name in CODEOWNERS and the workflow | `/slip-0019.md` | 14 | 0 |

Together 86 of 211. By distinct place (file, line, target), 78 of 134: a link's text is often read where its path is
not. The 24 relative links not counted as read are in `README.md`; they are checked as links. The three unread tokens name
`SLIP-0000`. The space form is that of the two newest documents, `slip-0025.md` and `slip-0027.md`: the house style is
moving to the form `tessr` does not read. Outside the total: 50 BIP-44 paths such as `m/44'/17'/` hold a coin type; none is read.

## Replay: 31 commits, 30 passed, 1 refused
- `059d2025` "slip-0027: initial commit" was refused, `E-ENTRY-UNREGISTERED`; the printed command cleared it. Right by the
  contract of the tool, since every file needs its number recorded; nothing was wrong in the document.
- Caught: nothing the project later repaired. Median hook 1.0 s.
- Not seen: coin type `1019` has two rows (`GEEQ` and `ZENO`, lines 1092 and 1093), added 2026-04-13, before the window,
  and still there. Nothing in the window was found broken that `tessr` should have seen. 16 commits added a coin type.

## By hand on the tip
- `tessr mint slip "Key derivation for silent payments"` gives `SLIP-174 slip-0174.md` with one line,
  `# SLIP-174 — Key derivation for silent payments`. The project would take 28 (its last ones are 21 to 25, then 27, all
  issued after 173), write `# SLIP-0174 : …` and a header block of six fields, and add a README row. All three are wrong.
- Writing `slip-0028.md` and running `tessr adopt slip-0028.md` works: the way this project must use the tool.
- A stub `slip-0018.md` can be adopted and clears one of the reserved findings, at the price of an extra document.
- Rename `slip-0021.md` to `slip-0029.md`: refused, `E-ENTRY-NAME`, right. It also raised the three placeholder findings as
  blocking, since the debt did not follow the file.
- Delete the cited `slip-0010.md`: refused, `E-ENTRY-UNBOUND`, right.
- Add a second row for coin type `28`: the commit passed in silence.

Coin types as rows, on a second clone (`config/registries.coins.toml`):
```
tessr: error[E-ADOPT-DUPLICATE]: slip-0044.md:1092:3: two rows have one key; … found key h1019 at lines 1092, 1093.
```
One duplicate blocks all 1,505 rows. With `ZENO` removed, 1,504 are adopted, and `COIN-1` is coin type 0, `COIN-60` is 59.
`tessr mint coin "Foo"` appends `| Foo |  |  |` after the last row, as `COIN-1505`. Declared beside the proposals, it is refused:
"a file registry's file lies inside another registry's storage path".

## Needs
`outside-number` (applicants choose 1,505 coin types; maintainers choose 24 proposal numbers), `own-row-number` (1,505),
`existing-duplicate` (1 pair blocks 1,505 rows), `citation-form` (125 unread), `false-alarm` (160), `house-form`,
`fork-contributor` (22 of 31 window commits come from outside contributors, by author or merge), `other:reserved` (2 numbers), and
`other:file-and-rows` (one file that is both a document and a table of numbers).

## What would make its maintainers refuse
Their own `check_slip44.py` already checks range, order, new duplicates and symbols in CI. `tessr` would add a second system
that is silent on that table and mints 174 when they want 28. Inferred.

## Not covered
Real forks and CI; the tables of `slip-0132.md` and `slip-0173.md`, which key by text and hold no number.
