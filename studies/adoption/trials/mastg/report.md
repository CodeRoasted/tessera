# OWASP MASTG: trial of `tessr`

**Verdict.** Poor fit: one series of seven (75 of 1,005 numbered documents) can be declared, and none of the project's
3,450 citations of its own documents is read. What works is the link check, whose 38 findings are all true, and the
guard against renaming or deleting the 75.

Tried at `eecafaded767`, build `3a7544fe983f`, schema 15. Everything below was run, unless marked inferred.

## What init said
`tessr init`, Enter at each of its three questions (9.6 s):

```
227 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: … init recognises none of your folders of documents …
  next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; …
```

"None numbered" is false: 1,005 files are named `MASTG-<TYPE>-<nnnn>.md`. Enter leaves nothing, which harms nobody.
Following the `next:` does harm. `setup declare techniques --prefix TECH` proposes `{PREFIX}-{n}.md`, not the template
the names follow, and `tessr adopt techniques --plan` then renumbers without a warning:

```
would adopt TECH-100	techniques/ios/MASTG-TECH-0058.md
```

124 of the 169 files would get another number than the one their name states; 45 keep theirs.

## Decisions on the way

| Question | Does the guide answer? | Settled |
|---|---|---|
| Which prefix, when ids read `MASTG-TECH-0032`? | Partly (UG 15.3): "uppercase, unique"; only the refusal says no dash | `BEST`, which nobody writes |
| How to keep the numbers in the names? | Yes (UG 16.1), against the draft's proposal | `file_name = "MASTG-BEST-{n:04}.md"` by hand |
| How to declare one series over `android/`, `ios/`, `generic/`? | No | Not possible; six series left out |
| 38 broken anchors | Yes (UG 2.2) | Debt, 29 files |
| `check_links = false`, which the draft wrote for one finding | Partly | Removed |

The configuration in `config/` declares `best-practices` alone, the only flat folder. It leaves out `TEST` (294
files, two top folders), `TECH` (169), `DEMO` (159), `KNOW` (142), `TOOL` (137) and `APP` (29).
A registry per subfolder would validate and would be wrong: each would mint a number that its sibling holds.

## Findings
38, all `E-LINK-ANCHOR`, **all true**. Proof: for each, no heading of the target has that slug under GitHub's rule or
python-markdown's, and the target holds no such HTML id. `Document/0x05h-Testing-Platform-Interaction.md` is down to
two headings, "Android Platform APIs" and "Overview", and 20 links still name its old sections. In the five sections I
looked up, the headings left the chapters in one commit, `cc2df355` (2025-07-21). The site's own build is in another
repository, so that it adds no anchor of its own is inferred.

## Citations

| Form | Occurrences | Read |
|---|---|---|
| `@MASTG-TECH-0032` in prose, a macro of the site | 2,293 | 0 |
| `@MASTG-BEST-0005`, the registered series | 43 | 0 |
| Bare id of an unregistered series: front matter, prose, paths | 953 | 0 |
| Bare id of the registered series, mostly `best-practices: [...]` | 161 | 0 |
| `MASWE-0035` and `MASVS-CODE-4`, documents of two other repositories | 422 | 0 |

A prefix matches `^[A-Z][A-Z0-9]{0,7}$`, so `MASTG-BEST` is refused; with `BEST`, the token never starts after a `-`.
The value at stake today is low: over the whole tree, only 2 ids name no document, and both are sample output in one
skill file.

## Replay
8 commits: 7 passed, 1 refused, rightly. `5d4ff8cc` adds `MASTG-BEST-0075`, unregistered; the printed `next:` adopted it
at 75, the number the project gave. The same commit adds 9 documents of other series, which nothing judged. No
citation broke in the window (computed at both ends).

By hand on the tip:

| Act | Result |
|---|---|
| Mint | `BEST-76`, `best-practices/MASTG-BEST-0076.md`: number and name right. The body is one line, `# BEST-76 — Rotate Signing Keys`; the 75 documents open with front matter (`title`, `id`, `platform`) |
| Rename `0005` to `0105` | refused `E-ENTRY-NAME`, right |
| Delete `0005`, named in 4 files | refused `E-ENTRY-UNBOUND`, right; the citers are not named |
| Add "See `@MASTG-BEST-0999`" | **passes** |
| Add `MASTG-BEST-0x01.md`, the project's placeholder | refused; the `next:` would give it a final number at once |
| Copy test `0026` into `tests-beta/` (one number twice) | the number is not seen; a broken link in it is refused |

## Needs
- `several-folders`: 930 documents meet it; for 771 it is the only obstacle to adoption.
- `other:number-twice`: 159 demos are `MASTG-DEMO-0149/MASTG-DEMO-0149.md`, two number fields; rule T1 allows one.
- `citation-form`: 3,450 citations, for a dash inside the prefix.
- `house-form`: every mint must be rewritten by hand.
- `first-minutes`: "none numbered", then a draft that renumbers.
- `fork-contributor`: contributors write `MASTG-BEST-0x01` and the team numbers before merging. Drafting is the same
  idea in another spelling.

## What would make its maintainers refuse
They already have `next_id.py`, `fix_ids.py` and a duplicate check in CI, for all seven series. `tessr` would replace
them for one, and would ask them to cite `BEST-5` where the site's macro needs `@MASTG-BEST-0005`.

## Not covered
The rendered site; whether `mas-website` rewrites links; drafting on a branch; a fork's pull request. First check
13.2 s, then 1.6 s, engine 326 MB, on a loaded machine.
