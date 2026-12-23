# `address-citation`: a document cited by its URL

The contract is ADR-draft-4ba790-1, with AC-draft-4ba790-2 to AC-draft-4ba790-7. Nothing here is built.
**The promise is not touched**: no rule below grants, reads or writes a number of a Ledger.

## 1. The need and its count

- Needs 1 and 20 of `needs.md`: documents cited by URL in 17 projects, by issue or pull request in 8, and an id refused
  although it is right, 61 findings in 8 projects.
- My own count, 2026-12-23: `python3 -I address_counts.py --list . > <file>`, then `python3 -I address_rules.py <file>`. It uses
  Tessera's markdown parser over the pinned clones, about 10 minutes. It differs from `needs.md`, which counted patterns.
- 2,521 URLs name a numbered document of the same repository, from another file, outside code. On 1,677 of their
  lines the id is not written, so nothing shows the citer today.
- By form: 1,563 the file on the host, 646 the issue or pull request, 186 a page of the site, 126 in other text.
- 1,350 more name the document they stand in: a header, a front matter. They would be no edge.

Every count takes each numbered document as an Entry. `k8s-keps` needs the piece `several-folders` for that, `peps` and
`jenkins-jep` need `formats`, and `ms-terminal` needs several name shapes.

## 2. Three designs

### A. Declared URLs, read as links (chosen)

Two keys hold URL templates. A URL that matches is a link edge, of the kind RUL-200 has. For Rust's proposals:

```toml
[links]
urls = ["https://github.com/rust-lang/rfcs/blob/main/{path}", "https://github.com/rust-lang/rfcs/blob/master/{path}"]

[registries.rfcs]
urls = ["https://github.com/rust-lang/rfcs/pull/{n}", "https://github.com/rust-lang/rfcs/issues/{n}",
        "https://rust-lang.github.io/rfcs/{n}-{title}.html"]
```

`tessr brief RFC-2071` then lists the files that link its pull request, its file or its page, each line ending `· link`.
`tessr check` reports the 4 URLs whose file has moved, such as `…/blob/master/active/0031-better-temporary-lifetimes.md`.

### B. A URL is a Citation

The same declaration, but the URL is a token: judged by the citations arm, rewritten when its number or path changes. For
Go's proposals, `https://golang.org/issue/n` with `n` an issue without a design would be `E-CITE-UNKNOWN`: 196 times there, 971
in six projects. To spare them B needs a state "issued elsewhere", for each number. It reads the same edges as A.

### C. The remote says it, with no key

The remote is `github.com/swiftlang/swift-evolution`, so `…/blob/<default branch>/<path>` is a path of the tree: GitHub's forms
are built in. The maintainer writes nothing. It reads 561 of the 738 file URLs of swift-evolution: 169 name the old branch, 8 the former
owner `apple`. It reads no `git.k8s.io` (189 edges), no `go.googlesource.com` (12), no number and no page (832 in markdown). A
fork's remote names the fork. And a repository that declared nothing gets new findings: rule 3 forbids it.

## 3. Compared

| | A. Declared, a link | B. Declared, a Citation | C. From the remote |
|---|---|---|---|
| Edges read, of 2,521 | 2,521 | 2,521 | 1,034; 1,437 if it knows the old branch names |
| True findings, dead URLs in markdown | 77 | 77 | 73 at most: rust-rfcs' 4 use the old branch name |
| Findings that nobody can repair | 0 | 971 | 0 |
| False findings removed, of 61 | 44 | 44 | 44, in a repository that declared nothing |
| Cost to the maintainer | 2 to 8 templates | the same, and a list of numbers | none |
| Who does not use it | pays nothing | pays nothing | gets new findings |
| A rename | the path is rewritten, the number is left | URLs edited by number | as A |
| The promise | not touched | not touched | not touched |

## 4. The rules, and what each finds

"True" means that I read the place, or that the script compared the path with the tree.

| Rule | True | False | Where |
|---|---|---|---|
| A file URL whose path the tip does not hold, written as a markdown link, definition or bare | 77 | 0 | k8s-keps 61, cosmos-sdk 7, rust-rfcs 4, jabref 2, swift-evolution 2, asvs 1 |
| The same in code spans, source and front matter: **not judged** | 8 | 122 | 119 of the false are in moj-modplatform, `…/environments/${name}.json`; 1 more is undecided |
| A fragment of a file URL that no heading makes | 2 | 0 | swift-evolution, cosmos-sdk; 195 land |
| A number with no document: **nothing** | – | 971 | ms-terminal 247, rust-rfcs 241, ember-rfcs 220, go-proposals 196, k8s-keps 61, jenkins-jep 6 |
| A page URL whose title is not the document's: **nothing** | 0 | 0 | none exists, so no rule |
| A URL at a commit or another branch: **nothing** | – | – | 210 name a path the tip does not hold; the tree cannot tell |
| A text that cites one Entry, a link that lands on another | 4 | 0 | below |

- Of the 77, git shows for 63 the present path of the renamed file. The finding does not print it: that needs a walk of
  the history. `tessr fix` repairs only a move of an Entry's file, as AC-518 states for a relative link.
- **The wrong pairs**, 4 links, 15 ids: `[SE-0366: Distributed Actor Isolation]` to the file of `SE-336`; `[RFC 192]` to `RFC-195`, 12
  ids over one definition; `[KEP-5004]` to issue 5278; `[KEP 1790]` to the folder of 1710. Two are written with a dash and are read
  today; the other two wait for the space (RUL-210). No relative link of the thirty disagrees with its text.

**The id that is the text of a link.** With a dash, 235 ids have no document. 160 are slips' test data. For the other 75:

| Its link | Ids | Then |
|---|---|---|
| leads to its own number's URL, or outside | 44: k8s-keps 42, rust-rfcs 2 | no finding, counted in one line; none of the 44 hides a defect |
| leads to a dead file, or inside the page | 2 | `E-CITE-UNKNOWN`, as today |
| none: prose, titles, templates | 29 | as today; 6 at least are real defects |

Read with a space, once RUL-210 is built, 146 more ids have no document, and the rule takes 102 of them out: 96 of rust-rfcs' 123.

An id **with** a document and a link that leads outside stays a Citation: 76 such ids, 72 right (35 in swift-evolution,
most to the review on the forum) and 4 wrong: "Winery's `ADR-0009`" and its neighbour in jabref, `KEP-3015` of another project twice in
k8s-keps. No rule I tried separates them: a fork's URL of swift-evolution has the shape of Winery's. Their remedy is ruled:
`winery::ADR-0009`, the scope declared `judged = false` (RUL-202.9).

## 5. Each project's lines

`GH` stands for `https://github.com`. Each line covers forms that occur in the clone.

| Project | `links.urls` | `registries.<key>.urls` | Edges |
|---|---|---|---|
| rust-rfcs | `GH/rust-lang/rfcs/blob/main/{path}`, the same with `master` | `GH/rust-lang/rfcs/pull/{n}`, `…/issues/{n}`, `https://rust-lang.github.io/rfcs/{n}-{title}.html` | 540 |
| ember-rfcs | `GH/emberjs/rfcs/blob/master/{path}` | `GH/emberjs/rfcs/pull/{n}`, `https://rfcs.emberjs.com/id/{n}-{title}`, `https://emberjs.github.io/rfcs/{n}-{title}.html` | 259 |
| go-proposals | `GH/golang/proposal/blob/master/{path}`, `https://go.googlesource.com/proposal/+/master/{path}`, `…/+/refs/heads/master/{path}` | `https://golang.org/design/{n}`, `…/design/{n}-{title}`, `https://golang.org/issue/{n}`, `https://go.dev/issue/{n}`, `GH/golang/go/issues/{n}` | 40 |
| swift-evolution | `GH/swiftlang/swift-evolution/blob/main/{path}`, with `master`, and `GH/apple/swift-evolution/blob/main/{path}` | none | 738 |
| k8s-keps | `GH/kubernetes/enhancements/tree/master/{path}`, `…/blob/master/{path}`, `https://git.k8s.io/enhancements/{path}` | `GH/kubernetes/enhancements/issues/{n}`, `https://kep.k8s.io/{n}` | 707 |
| jabref | `GH/JabRef/jabref/blob/main/{path}` | `https://devdocs.jabref.org/decisions/{n}-{title}.html` | 7 |
| slips | `GH/satoshilabs/slips/blob/master/{path}` | none | 41 |
| ms-terminal | `GH/microsoft/terminal/blob/main/{path}` | `GH/microsoft/terminal/issues/{n}` | 46 |

- **A branch renamed**: GitHub sends the old name on, so `master` stays right in rust-rfcs, ember-rfcs and swift-evolution, where 399 URLs
  still use it. It is one more line. The forwarding is known of GitHub, not run here.
- **A folder's URL** names its document in 429 of the 511 file URLs of k8s-keps, `…/tree/master/keps/sig-node/2371-cri-pod-container-stats`.
- **`pull/{n}` is left out for k8s-keps**: a KEP takes its issue's number, and `[KEP-3937](…/pull/3938)` is right. Declared, it would
  be wrong edges with no finding. This is the one thing a maintainer can get wrong here.
- **Share of the places read**, at most, with the trials' totals: ember-rfcs 25 of 607 becomes 280, go-proposals 7 of 53 becomes 47,
  rust-rfcs 35 of 1,344 becomes 569. All three pass the 40 % of "usable"; rust-rfcs by two points.

## 6. The choice, and what is wrong if it is wrong

**A.** It reads what B reads and refuses nothing that is right. It serves the hosts C cannot see, and costs nothing to who
does not declare it. RUL-200 already decided every question about a link: the kind, the two ends, history, debt, the rewrite.

If A is wrong, then in one of these ways: a maintainer declares a tracker whose numbers are not the documents'; an id
excused today binds to another document later; a wrong id passes since its link leads outside. None gives a number
twice. The first two are silent, and the record says so.

**Smaller, if the owner wants less**: the two keys and the edges alone (sections 2.1 and 2.2 of the record). That gives all
the reading and none of the 77, the 44 and the 4.

## 7. Rulings to change

| Where | Old | New |
|---|---|---|
| RUL-200, point 1 | "a link's destination is still read as a path" | "a link's destination is read as a path, or, where the configuration declares it, as a URL of a file or of an Entry" |
| RUL-200, point 4 | "A link has the two findings of the links arm, and no other." | "A link has the two findings of the links arm, and, where its Registry declares `urls`, a third: its text cites one Entry and it lands on another." |
| RUL-200, point 6 | "A link whose text cites one Entry and whose destination lands on another has no finding." | the same, with "in a Registry that declares no `urls`" |

If the owner refuses points 4 and 6, `E-LINK-PAIR` and its criterion go and the rest stands. RUL-202, RUL-206 and
RUL-210 stay as they are: `E-CITE-UNKNOWN` still names no exemption in its `next:`.

Sentences elsewhere that would change once it is built: ADR-7.2, "A link destination is a path, never a Citation" (its amendment lists
relative links alone); ADR-8.2, that a destination with a scheme is never judged; ADR-1.2, the keys read from the Default branch;
UG-15, the table of keys; UGD-7.1 and its `untracked links:` neighbour; the page of `E-CITE-UNKNOWN`; AC-517 stays, since
its fixture declares no key.

## 8. What the prototype must prove

1. The six criteria, on their fixtures.
2. On `rust-rfcs`, `ember-rfcs`, `go-proposals` and `swift-evolution` with the lines of section 5: the edges, within 2 % of the
   table less the documents each configuration leaves out, and the dead URLs, exactly 4, 0, 0 and 2.
3. On `k8s-keps`, over the build of `several-folders` if it exists, else `sig-node` alone: the ids no longer refused, and the pair.
4. On `jabref`, `slips` and `ms-terminal`: no new finding but jabref's 2 dead URLs.
5. On `govuk-aws` with no key: the same bytes as main, and a warm check within the spread of ten runs of main. With the keys on
   `k8s-keps`: the first check at most 10 % slower.
6. The replay again of the windows of the four projects of point 2: no commit refused that main accepts, but for a URL that is dead.

## 9. Left out

- `#n`, `GH#n`, `RFC #n` and `owner/repo#n`: the piece `spelling`. They are most of the 6,969.
- URLs with a site's own path rules, and fragments of a site's pages: `site-links`.
- Another repository's documents by URL: a scope does it (ADR-33).
- `init` proposing the lines from the URLs it counts. It would be cheap and is the next thing to ask of `first-minute`.
- `tessr brief <URL>`: useful to an agent that is handed a link, and no trial needed it.
- slips' two reserved numbers and k8s-keps' 15 proposals named in prose: a link, or a directive.
