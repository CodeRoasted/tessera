# rust-rfcs: Rust RFCs

`tessr` adopts 647 of the 648 RFC files with one command and one excluded redirect, but it cannot give this project a
number, and it reads 35 of the 1344 places where one RFC names another. Fit: **poor**. Rust takes an RFC's number from
its pull request, so `tessr mint` grants a number GitHub gives to something else.

Tried at `8d546453`, build 3a7544fe983f. Everything is a command's output unless marked *inferred*.
## What init said
Enter at every question: 8 s, three questions, and nothing is declared or written.

```
text: 648 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]
nothing declared
next: to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>
```

True, but it leaves the prefix blank although 14 `RFC-n` tokens and 14 link texts `RFC n` show it. It does not say that the
numbers are pull request numbers. A maintainer who takes the printed command and fills in `RFC` gets a very good draft:
`setup declare text --prefix RFC --plan` found the template, proposed `candidates = "named"` for the annexes and
translations of RFC 3392, and marked `2071-impl-trait-type-alias.md` as "a redirect" to the other file of that number.

## Decisions
| Question | Does the guide answer it? | Settled |
|---|---|---|
| Declare a folder `init` does not know | yes, UG-2.1 | `RFC` over `text` |
| Two files state 2071 | the command does; UG-2 does not mention it | excluded the redirect |
| Nine files beside RFC 3392 | yes, UG-15.4 | `candidates = "named"` |
| Judge links, or take the drafted `check_links = false` | the key is listed (UG-15.3), the choice is not discussed | judged |
| Numbers come from pull requests | **no** (UG-17.2 only says a mint always gives the next number) | never mint, adopt only |

## Findings: 314 (134 true, 6 false, 174 noise, 0 undecided)
| Code | True | False | Noise |
|---|---|---|---|
| `E-LINK-ANCHOR` | 124 | 0 | 123 |
| `E-LINK-TARGET` | 10 | 4 | 51 |
| `E-CITE-UNKNOWN` | 0 | 2 | 0 |

- **Noise, rule A (174)**: a link definition whose label no text of the file uses, such as `[alternatives]: #alternatives`
  left by the RFC template under a renamed heading. Computed over each file; a reader never sees it.
- **True, rule B (80)**: `[ID](#ID)` where the heading's id is `id`. 73 are in one file, `2963-rustdoc-json.md`. I count
  them true because browsers compare ids exactly and none of the 46 links to a section of the published book has a
  capital (*inferred*: the book was not rendered, and GitHub may be more tolerant).
- **True, rule C (44)**: I recomputed the anchors of the target and none matches. The 10 dead targets include
  `www.boost.org/…` without `https://` and `(https://…)` in a link definition.
- **False (6)**: `RFC-3683`, twice, is a pull request with no file here and is cited correctly. Three links in text
  drafted for the Cargo book are right where that text will land. One is a placeholder in a quoted template.

## Citations: 1344 places, 35 read
| Form | Example | Citing | Read |
|---|---|---|---|
| `RFC n` | `RFC 1522` | 629 | 14 (as links on the same line) |
| pull request URL | `github.com/rust-lang/rfcs/pull/2071` | 525 | 0 |
| file URL on GitHub | `…/blob/master/text/0736-….md` | 147 | 0 |
| `rust-lang/rfcs#n` | `rfcs#3729` | 145 | 0 |
| published book URL | `rust-lang.github.io/rfcs/3514-….html` | 118 | 1 (as a link) |
| `RFC #n` | `RFC #1236` | 71 | 0 |
| `rfc-n`, lower case | `[rfc-2699]` | 67 | 0 |
| relative link | `./2005-match-ergonomics.md` | 22 | 22 |
| `RFC-n` | `RFC-0736` | 14 | 14 |
| `RFCn` | `RFC1592` | 11 | 0 |

Forms overlap; the total counts file, line and target once. Reading `RFC n` would bring a second problem: 123 of those
629 name 52 numbers with no file here: a closed or open pull request, or an IETF document (`RFC 2119`, `RFC 3339`).

## Replay: 6 commits, 3 passed, 3 refused, all 3 wrongly
- `34360006`, `5c1a4863`, `8d546453` each add an RFC at the right number, and each is refused `E-ENTRY-UNREGISTERED`. The
  document has nothing to repair. `next:` works, and only for somebody who may push. All three came from forks.
- `34360006` also shows one right finding (`#why-reject-pinned-unavailable-versions-during-resolution`, still dead at
  the tip) and one wrong one (`registry-index.md`, Cargo book text).
- Unseen: none found. All 257 absolute URLs to the project's own files name a file that exists.
- With `policy.adopt_on_commit = true` (tried by hand) the hook adopts the file and the commit passes. For someone
  who cannot push it stops with `E-ALLOC-REMOTE` and advises `mint --provisional`, which would give another number.

By hand at the tip:
- `tessr mint rfcs "My awesome feature"` gives `RFC-4033`. Pull request 4033 is a typo fix, already merged. The file holds
  one line, `# RFC-4033 — My awesome feature`; the template has four fields and no such title.
- `text/0000-my-feature.md`, the name the README asks for, is refused `E-FORM-NAME`.
- Renaming a file names both links it breaks, and reports two older findings of that file as if they were new.
- Deleting RFC 1647 names both links to it. Deleting RFC 3892 is refused without naming its citer, `3983-bf16.md`.

## Needs
| Need | Count |
|---|---|
| `outside-number` | all 647; blocks minting |
| `citation-form` | 1309 places unread |
| `fork-contributor` | 3 of 3 new RFCs in the window; 247 of the last 290 pull request merges |
| `false-alarm` | 6 |
| `house-form` | every mint |
| `first-minutes` | init declares nothing |
| `existing-duplicate` | 1 number, solved by one `exclude` line |
| `other:draft-number` | 203 files once landed as `text/0000-…`, 5 since 2024 |
| `other:no-title` | 641 of 647 entries are listed as `""`: RFCs carry no title heading |

## What would make its maintainers refuse
The number: they already have one that nobody can take twice, and `mint` would compete with it. Then a red check on every
outside pull request until a maintainer runs `tessr adopt`, in return for a tool that misses 97% of the citations.

## Not covered
No CI run, no hosted fork, no rendering of the book. Time to reach the configuration was not measured. The machine was
shared, so times are high: first check 30 s, warm check 1.1 s, engine 252 MB.
