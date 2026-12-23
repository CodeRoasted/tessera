# Trial: `jabref` (JabRef, MADR records beside a Java application)

**Verdict: usable.** This project has the very problem `tessr` solves, five numbers given twice on `main` in three years,
and once configured the check is quiet, fast and reads most of its citations. But `init`'s own draft is refused by
`init`'s own next step, contributors work from forks and cannot take a number, and a minted record lacks what its site needs.

Tried at `a78882e8`, `tessr` build `3a7544fe983f`. All below was shown by a command, unless marked inferred.

## First ten minutes
`tessr init` with Enter took 52 s, plus 24 s for `--plan` (loaded machine). It got the main things right:

    docs/decisions: 87 files. Declare it as a registry? [Y/n]
      prefix [ADR]: 72 links name a file of docs/decisions as ADR <n>, each its own number; 98 tokens ADR-<n> name 37 numbers …
      86 numbered, ADR-1 to ADR-86
      1 excluded (states 0, and an id's number is at least 1): …/0000-use-markdown-architectural-decision-records.md

**Enter at every question leaves nothing.** The printed `next:` is `git add … && git commit … && git push …`. The commit
is refused by the hook `init` just wrote:

    tessr: error[E-CHECK-LEDGER]: … found E-HISTORY-NUMBER at ADR-40: docs/decisions/0040-use-one-form-for-singular-and-plural.md
    stated 40 until commit a66bc6c6fffe … and docs/decisions/0040-display-front-cover-in-preview-tab.md, another document, states it
      next: move the horizon past the deletion: tessr setup horizon a66bc6c6fffe…

The way out it names drops 8,754 of 13,390 commits from the read and has no way back (UG-18.7). The milder one, `--reused
ADR-40`, is named by `tessr setup declare`, not here. `init` could have said so before drafting.

Also said, and of no use to a newcomer: eight `held:` lines offering the prefixes `DE`, `EPL`, `GPL`, `M`, `MPL`, `S11219`,
`UTF` and `BSD`, from licence names and `UTF-8`, and one for `ADR`, already chosen. And a true warning that is easy to miss
in the middle: `adr-template.md`, a template, would refuse every commit that changes it.

## The configuration (`config/registries.toml`)
| Question | Does the guide answer? | Settled |
|---|---|---|
| Number 40 has two documents in history | Yes, UG-18.5, the chapter on "red buttons"; not UG-2 | `setup declare … --reused ADR-40` |
| Record `0000`, which `RULES.md` cites | Partly: the tool says rename it; the guide is silent | left out; the citation is unread |
| `adr-template.md` is a candidate, and holds `superseded by ADR-0123` | Yes, UG-15.4 and UG-2.2 | excluded twice: from the registry, and from citations |
| Dead links outside: debt or fix? | Yes, UG-2.2 | debt, 3 files |
| Seven numbered pages in the workspace guide | Yes, UG-1.2 | judged as they stand: they are chapters |
| Sections a new record must hold | Yes, UG-14, but the proposal makes all optional | no shape |

`setup declare` was refused twice before it wrote (62 s, then 7 s); both `next:` lines were right.

## Findings: 4 (3 true, 1 false)
- True, 3: links in `code-quality.md:58` and `teaching.md:154, 158` to `development-strategy.md`, deleted in `4916a012a4`.
- False, 1: `CONTRIBUTING.md:17` links `#choosing-a-task-`. The heading ends with a badge image. `tessr` puts the image's
  alternative text in the anchor (verified: `#choosing-a-task-join-the-chat-at-…` passes). GitHub does not (inferred).

## Citations: 161 places, 118 read, 43 unread
| Form | Example | Occurrences | Read |
|---|---|---|---|
| `ADR-n`, padded | `// ADR-0038` | 99 | 97 |
| `ADR n`, a space | `ADR 57, which superseded` | 26 | 19, by their link |
| relative link to the file | `(../decisions/0083-share-bundled-ltwa-data.md)` | 76 | 46 as links; 28 more by the id in their text |
| URL of the published site | `https://devdocs.jabref.org/decisions/0084-….html` | 6 | 0 |
| URL on GitHub | `…/blob/main/docs/decisions/0064-…md` | 1 | 0, but the id in its text is read |
| OpenFastTrace tag | `// [impl->adr~hardcode-fieldnames~1]` | 31 | 0 |

- The tag is their official way from code to a decision (`RULES.md`): 18 records declare such a name, 31 places cite one.
- Two reads are wrong: `0020:59` and `60` cite "Winery's `ADR-0009`" and "`ADR-0010`", another project's records, with its URL.
  `tessr` binds them to JabRef's 9 and 10, silently.
- `docs` holds 400 `req~…~1` and `feat~…~1` items, cited from code by name. Outside `tessr`'s reach.

## Replay: 221 commits, one month; 218 pass, 3 refused
The three are the three new records (`0084`, `0085`, `0086`).
- `E-ENTRY-UNREGISTERED`, 3 times, right: the author chose the number by hand; `tessr adopt` took it each time.
- `E-CITE-UNKNOWN`, 12 times in 2 of these commits, wrong: they cite the record the same commit adds. The message says the id
  "is above this clone's view" and `next: tessr system fetch`, which cannot help. Adopting the file cleared all 12.
- Caught that the project later repaired: nothing in this window. Median hook time 0.9 s, maximum 3.7 s.
- Before the window, in history: `0027`, `0051`, `0067` and `0072` each named two living records on `main`, and `0040` went to
  a new record hours after its first holder was renumbered. All were repaired by renaming. The last, on 2026-09-10 ("Give
  the stable-branch ADR a free number"), came two months after their CI began to lint the folder for collisions.

By hand on the tip:
- `tessr mint` gives `ADR-87`, `docs/decisions/0087-use-virtual-threads-for-fetchers.md`: number and name right. Content: one
  line, `# ADR-87 — Use virtual threads for fetchers`. Theirs start with `nav_order: 87` and `parent: Decision Records`,
  without which the site does not file the page (inferred), and no title of the 87 states a number.
- Rename of the cited `0045`: refused, 3 dead links (right). Delete of `0009`: refused (right), without naming the
  file that cites it. A second `0072`: refused as unregistered; the message does not say that 72 is taken.
- Following their rule (copy the template): refused for the file, and for the template's comment `ADR-0123` if it is kept.

## Needs
| Need | Count |
|---|---|
| `fork-contributor` | the documented way in is a fork; 29 records in a year by 12 authors |
| `first-minutes` | `init`'s next step is refused; 8 useless `held:` lines |
| `house-form` | every mint: no front matter, foreign title |
| `named` | 31 tags to records by name; 400 requirement items by name |
| `citation-form` | 10 places: 5 with a site URL, 5 with only `ADR n`; the 31 tags are counted under `named` |
| `false-alarm` | 1 finding, and 12 refusals beside a new record |
| `other:zero` | 1 record numbered 0, cited in `RULES.md` |
| `other:foreign-id` | 2 citations of another project bound to theirs |
| `other:reused-number` | 1 number, blocks all 86 until declared |

## What would make its maintainers refuse
A newcomer's pull request with a record would stay red until a maintainer adopts it (UG-10.2). They already have a linter for
collisions and a traceability tool; this adds a third system.

## Not covered
A real fork; two pull requests racing for a number, the case that matters most here; the Action.
