# cosmos-sdk

**Fit: good.** The 60 decision records in `docs/architecture` adopt cleanly, a mint gives the number and file name the project
wants, and the check finds 62 broken links, all real by my recount. A newcomer does not get there by Enter: that declares
nothing.

Commit `c0804680`, `tessr` build `3a7544fe983f`. "Inferred" marks what I did not run.

## What `init` said (222 s in the harness, 18 s for the questions)
```
docs/architecture: 62 numbered documents (ADR). Declare it, exclude it, or judge it as it stands? [judge]
docs/docs/build/abci: 4 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]
```
- Eight questions, one per folder. One is about records; seven are about tutorial pages whose number is their place in the
  sidebar (53 files). Nothing in the wording tells the two apart but "(ADR)".
- **Enter at every question leaves nothing**: `nothing declared`, no file, no hook.
- With `declare` for the first folder, `init` asks which of three files is `ADR-50`, a good question, and then prints eight
  `held: prefix …` lines that propose `ABCI`, `V`, `ABS`, `BIP`, `BSD`, `F`, `C` and `D` for a folder whose files all say `adr`.
- It drafts `check_links = false`, which hides one true finding, and debt for 29 files, 21 of whose links are right.
- `docs/rfc`, with one numbered document, is not mentioned.

## Decisions
| Question | Does the guide answer? | How I settled it |
|---|---|---|
| What is "judge it as it stands"? | UG-1.2: "answer `declare`, since Enter declares nothing" | declared |
| Three files state `ADR-50` | the terminal and `setup declare` do; I did not find it in UG-2 | the main text is the record, both annexes excluded |
| `PROCESS.md` and `adr-template.md` | UG-15.4 | excluded |
| 21 links to files the site build copies in | UG-15.3, one line on `links.untracked` | ten patterns, read from `docs/pre.sh` |
| 62 broken links | UG-2.2 | debt, 21 files; links judged everywhere |
| Declare `docs/rfc` too? | No | no: one document, and 6 false findings for `RFC-6902` and `RFC-6962` of the IETF |
| Seven folders of numbered tutorials | No | left undeclared |

## Findings: 83, of which 62 true and 21 false
| Class | Code | Count | Rule and proof |
|---|---|---|---|
| true | `E-LINK-ANCHOR` | 50 | no heading, `id` or `name` in the target gives the anchor |
| true | `E-LINK-TARGET` | 12 | no file at that path |
| false | `E-LINK-TARGET` | 21 | `docs/pre.sh` copies the target there; all sources exist. Gone with `links.untracked` |

I recomputed all 62 with a separate script. It disagreed on two, `#flags`, and `tessr` was right: that heading stands inside an
HTML comment. The site only warns on broken links (`onBrokenLinks: "warn"`), so the build does not stop them.

The best of them: `x/distribution/README.md:110` links `#grpc`, and a heading `### gRPC` stands at line 800. The code block opened
at line 719 with four backticks is closed with three, so by the Markdown rules the last 368 lines are one code block. `tessr`
reported the symptom, "holds no anchor #grpc", and not the cause.

## Citations (a document naming itself left out)
| Form | Example | Occurrences | Read |
|---|---|---|---|
| Token with a space | `ADR 038` | 153 | 97, all through the link they stand in |
| Relative link | `](./adr-038-state-listening.md)` | 130 | 129 |
| Token with a dash | `ADR-028` | 101 | 101 |
| GitHub URL | `https://github.com/cosmos/cosmos-sdk/blob/main/docs/architecture/adr-030-authz-module.md` | 35 | 0 |
| Link into the site's copy, or from another folder | `](../../build/architecture/adr-027-….md)` | 11 | 3 |
| Site URL with no extension | `https://docs.cosmos.network/main/build/architecture/adr-059-test-scopes` | 7 | 0 |
| No separator | `ADR43` | 1 | 0 |

Together 330 of 438; by distinct place 216 of 281. The project's own `RFC 001` is written 5 times and not read, since it is not
declared.

## Replay: 23 commits, 23 passed, 0 refused
No commit of the window touched a record or a page under `docs/docs`; most are dependency bumps and test repairs. Caught: nothing.
Broken and unseen: nothing found. The window says little about daily use. Median hook 0.8 s.

## By hand on the tip
- `tessr mint adr "Parallel ante handler"` gives `ADR-77 docs/architecture/adr-077-parallel-ante-handler.md`. Number and name are
  right by `PROCESS.md` ("`adr-next_number-title.md`"). The one line, `# ADR-77 — Parallel ante handler`, should be `# ADR 077: …`,
  and the project's template is ignored.
- A copy of the template named `adr-078-foo.md`: refused until `tessr adopt`, which then gave 78.
- Two files that both take 077: the second is refused, `E-ADOPT-NUMBER-TAKEN`. This is what the project has no guard for.
- Delete the cited record 038: refused twice, for the lost record and for the index's link. Right.
- Rename the file of record 022: refused for two links, right. With those repaired the commit passes, while
  `docs/docs/learn/advanced/11-runtx_middleware.md:11` still links the old name: `links.untracked` silences the site's copy whole.

## Needs
`first-minutes` (Enter declares nothing for 60 records; seven questions of eight are beside the point), `existing-duplicate` (2 annexes
kept out), `false-alarm` (21), `citation-form` (108 unread), `house-form`, `outside-number` (none seen: the author takes the next),
`fork-contributor` (outside authors propose records by pull request, inferred), and `other:built-copy` (links to a folder the build copies
are either all false or all silent: 21).

## What would make its maintainers refuse
A Go project of 4,293 files whose newest record dates from March 2025: a hook on every commit is much for that. Inferred.

## Not covered
The rendered site was not built. The Go module changelogs and the numbered tutorials were not declared.
