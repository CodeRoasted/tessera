# `stylecop`: DotNetAnalyzers/StyleCopAnalyzers, one page per lint rule, in four languages

**Verdict: poor.** 207 of the 211 English rule pages can be declared with four hand-written lines, and the check is then
quiet and correct (0 findings, no false alarm). But `tessr` reads none of the 13,832 plain `SA1000` citations (only links),
its next number is never the one the project wants, and `init` says that these 844 numbered pages are not numbered.

Tried at `b8f1943c`, build `3a7544fe983f`. Everything below was run, unless marked *(inferred)*.

## What `init` said

```
7 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; ...
```

- Enter everywhere: nothing written, exit 1, 5.9 s. A harmless end, but no use.
- "None numbered" is false: `documentation/` holds `SA1000.md` ... `SA1655.md`, and three translated folders repeat them.
- Following the `next:` misleads. `tessr setup declare documentation --prefix SA --plan` drafts the default
  `{PREFIX}-{n}.md` and prints `892 not numbered (unregistered until adopted)`. Its 12 candidate templates (UGD-2.2.1)
  include none without a dash, and nothing in the output says that a template can be written by hand.

## The decisions towards the best configuration (`config/registries.toml`)

| Question | Does the guide answer? | Settled |
|---|---|---|
| How are files named `SA1000.md` read? | UGD-16.1.1 gives the grammar; no example has no separator | `{PREFIX}{n:04}.md` validates and numbers all 207 |
| 17 other pages and 3 language folders lie in the same folder | UG-15.4 | `candidates = "named"` |
| The 4 `SX` pages (`SX1101`, `SX1309`, `SX1309S`, `SX1412`) | UGD-15.8, rule S3 | Left out: `storage paths overlap ... which equals` |
| The 633 translated pages | Not addressed | Left out. See `copies` |
| Which number does a new rule take? | UG-17.2: always the next | No setting; write the file, then `tessr adopt` it |

No minutes were measured: a reader who had already read the guide wrote it.

## Findings

0 in total, 0 hidden. A script of mine over all relative links of all Markdown files also found no missing target, so the
silence is right. It did not judge fragments; `tessr` judges them and found none broken.

## Citations (whole tree, other than a page naming itself)

| Form | Occurrences | Read |
|---|---|---|
| `SA1000`, bare: prose, `#pragma`, C# strings, `.resx`, rule sets | 13,047 | 0 |
| the same after `(`, `[` or `/` | 785 | 19 (through a link round it) |
| `[SA1000](SA1000.md)` | 917 | 229 |
| `SA1000.md` as a file name (`toc.yml`) | 1,034 | 0 |
| inside an identifier, `SA1000UnitTests` | 184 | 0 |

- By distinct place: 248 of 14,363 read. All 248 are links; no id is read as a Citation.
- Of the 688 unread links, 687 are the translations' own links to their own copies (229 x 3), one is a test fixture.
- 1,838 of the bare ones are in Markdown code, which `tessr` never reads by rule.
- `SA-1000` occurs nowhere. `id_separator = ""` is decided, not built. Once built it would read most of the 13,832, and
  would then meet non-rules: `SA9999` (3 places in tests) and `SA0000`/`SX0000` ("Special Rules (`SA0000`-)", 4 each).

## Replay of the window (23 first-parent commits, all judged)

19 pass, 4 refused, all `E-ENTRY-UNREGISTERED`: `SA1655`, `SA1521`, `SA1522`, `SA1146`, each a new rule page written by
hand. I count them as right: the number was claimed by nobody, which is the one thing the maintainer would adopt `tessr`
for, and `tessr adopt <file>`, as `next:` said, cleared each. The pages themselves had no defect. Nothing was caught that
the project later repaired, and I found no breakage in the window that went unseen.

By hand on the tip:

| Act | Result |
|---|---|
| `tessr mint rules "Do not compare ..."` | `SA-1656 documentation/SA1656.md`: a *documentation* rule's number for a *readability* rule (the project took `SA1146`). First line `# SA-1656 — ...`; the house writes `# SA1656: ...` (stated in `CONTRIBUTING.md`). No translation, `toc.yml` or category row |
| write `SA1147.md` and its 3 copies, commit | refused once; `tessr adopt` grants `SA-1147`; commit passes. A good way of working |
| rename `SA1147.md` to `SA1148.md` | refused, `E-ENTRY-NAME`: right |
| delete `SA1000.md` | refused, `E-ENTRY-UNBOUND` and the link in `SpacingRules.md`: right. The three translations, `toc.yml` and the C# code that name it are not mentioned |
| delete `zh-cn/SA1000.md` alone | refused only because `zh-cn/SpacingRules.md` links it |

## A defect: a byte-order mark hides the title

168 of the 207 pages open with a UTF-8 byte-order mark. For exactly those, the first heading is not read:
`tessr status rules` prints `SA-1019 ""`, and `tessr brief SA-1000 --short` starts with `SA-1000 · · lines 1-49`. Removing
the three bytes from `SA1019.md` gives `SA-1019 "SA1019: Member access symbols should be spaced correctly"`.
Files saved by Visual Studio often carry the mark *(inferred)*, so other .NET projects would meet this.

## Needs

| Need | Count | Note |
|---|---|---|
| `citation-form` | 13,813 unread | no separator; blocks no adoption |
| `copies` | 633 pages kept out | One registry per language does work (`CSA`, `RSA`, `ZSA` with the literal template `SA{n:04}.md`: 208 adopted each, a deletion refused), but `ZSA-1000` is an id nobody uses and each new rule needs four adoptions |
| `other:number-blocks` | 4 of 4 new rules | numbers go up inside a block per category (10xx spacing, 11xx readability, ...); a mint gives the overall next |
| `other:two-prefixes-one-folder` | 4 pages kept out | rule S3; one of them, `SX1309S`, also has a letter after the number |
| `house-form` | every mint | title form, four languages |
| `first-minutes` | 844 numbered pages called "none numbered" | |
| `other:byte-order-mark` | 168 pages with no title | |

## What would make its maintainers refuse

They already have a unique number by review, one person wrote most of the window's rules, and analyzers with one id would
clash at build *(inferred)*. `tessr` would add one command per rule and give back a check of links that are not broken.

## Not covered

Two contributors taking one number at once; a fork's pull request; the DocFX site's own resolution (all links resolve in
the tree, so nothing hung on it).
