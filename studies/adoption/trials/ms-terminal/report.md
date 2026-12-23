# Trial: Windows Terminal specifications (`ms-terminal`)

**Verdict.** Poor fit: specs are named in five shapes and a template takes one, so 19 of 52 numbered files adopt, their
numbers are GitHub issues, and `#n` and `GH#n` are never read. The link check earns its place: in 37 replayed commits it
refused one, rightly, for four dead links that are still dead three years later.

Commit `852689efb1`, 3,682 files. Everything below was run unless marked *inferred*.

## What init said (4 s; `--plan` 28 s)

```
doc: 2 numbered documents (ROADMAP). Declare it, exclude it, or judge it as it stands? [judge] <Enter>
nothing declared
```

It took `roadmap-2022.md` and `roadmap-2023.md` for documents 2022 and 2023, and said nothing of the 52 files named by a
number under `doc/specs`. Enter leaves nothing. `tessr setup declare doc/specs --prefix SPEC --plan` is no better:
`58 not numbered (unregistered until adopted)`, with the default template.

## The decisions
| Question | Does the guide answer? | How I settled it |
|---|---|---|
| Where are the numbered documents? | No | Read the folder myself |
| A template with `#` and spaces | Yes, UG-16.1 | `#{n} - {title}.md` is accepted |
| Every adopted file is then unbound | No | Trial and error, below |
| Specs in a folder of their own | Yes: one template | Left out |
| Two files state `2046` | Yes | Kept `Command Palette`, excluded the addendum |
| Which prefix? | No | `SPEC`; the project writes `#` and `GH#` |

**A defect, met on the obvious configuration.** With `path = "doc/specs"` and `file_name = "#{n} - {title}.md"`,
validation passes and 19 files are adopted; the next check loses all 19:

```
error[E-ENTRY-UNBOUND]: SPEC-532 is unbound in the worktree tree: the ledger records it as
#532 - Panes and Split Windows.md, a locator of the other storage kind
```

A recorded name that begins with `#` is taken for a row of a file. A mint then writes a file whose commit is refused.
With `path = "doc"` and `file_name = "specs/#{n} - {title}.md"` all 19 bind. That is `config/`; nothing leads there.

## Findings: 28
| Class | Count | What |
|---|---|---|
| true | 11 | 5 links to specs or a page not there, 1 picture in another letter case, 3 malformed anchors, a missing folder, a nested link |
| false | 2 | `#user-content-footnote-1`, the id GitHub makes from `<a id="footnote-1">`; a link in a text that a bot posts in pull requests (*inferred*) |
| noise | 2 | anchors in a vendored Chromium file |
| undecided | 13 | `#Future-Considerations` for a heading GitHub names in lower case; it hangs on GitHub's script |

Rules: a target is true when the path is absent from the tree; an anchor is undecided when it exists in another letter
case. All 28 were also read.

## Citations
| Form | Occurrences | Read |
|---|---|---|
| `#n`, `[#n]` | 596 | 0 |
| `GH#n`, in C++ comments | 529 | 0 |
| `microsoft/terminal/issues/n` | 245 | 0 |
| relative link to a spec | 12 | 5 (4 refused as dead) |
| absolute URL of a spec | 2 | 0 |

Most numbers have no spec. 184 distinct places name one that has: 5 are read. One link makes an edge that
`tessr brief` shows; the correct links to unadopted specs are judged and give none.

## Replay: 37 commits, 35 pass, 1 refused rightly, 1 for older findings only

`3b5e5cf5f1`, "Update paths to use linking within repo instead of github URL", rewrote URLs as relative links. The hook
names four that lead nowhere, for instance `./doc/specs/%232046...` written inside `doc/specs/#6899 - Action IDs/`.
Two were right as URLs and broke there; two were dead already. All four are findings at the tip.
Not seen: line 616 of `#1032`, a definition with bare spaces in its path, which makes no link at all.
No numbered document was added in the window, so mint and adopt were tried by hand:

| Act | Result |
|---|---|
| `tessr mint specs "Tab groups in the title bar"` | `#13001 - tab-groups-in-the-title-bar.md`, `# SPEC-13001 — ...`: wrong number, lower case and dashes where names are in plain words, no front matter |
| add `#17000 - Sixel/spec.md` | accepted in silence; then a flat `#17000 - Other.md` adopts as `SPEC-17000`: one number, two specs |
| add `#17001 - Flat Spec.md` | refused until adopted, though named as the project wants |
| rename or delete `#2046`, which another spec links | refused with the link, right |
| move `#980` to `drafts/` | refused `E-ENTRY-NAME`, wrong: the project keeps drafts there |

## Needs
| Code | Count |
|---|---|
| `other:one-template` | 29 files kept out: 14 `#n - T/#m - T.md`, 8 `#n - T/spec.md`, 7 other names in a numbered folder |
| `outside-number`, `house-form`, `fork-contributor` | every new spec; forks not simulated |
| `citation-form` | 179 of 184 places unread |
| `first-minutes` | 52 files unseen |
| `several-folders` | `drafts/` shares the numbers; it alone keeps out 1 file |
| `existing-duplicate` | 4 numbers over 9 files, mostly parts of one spec |
| `other:own-metadata` | 3 specs whose `issue id:` is not their file's number (`#532` says 523); nothing reads it |
| `named`, `false-alarm` | 4 specs; 2 findings |

## What would make its maintainers refuse
The first screen offers two roadmaps as numbered records; the obvious template breaks; most specs stay outside.

## Not covered
Letter case in GitHub anchors. First check 18 s, warm 0.7 s, engine 301 MB, on a shared machine (load 8 on 4 cores).
