# `address-citation`: a document cited by its URL

The contract is `ADR-draft-4ba790-1`, with `AC-draft-4ba790-2` to `AC-draft-4ba790-8`. The review and its answers, the tests, the prototype
and the judge's verdict, "accepted with reserves", stand beside this file. No prototype is meant to be merged.

**The promise, and what remains.** No rule below grants a number, so none goes to two documents. One rule touches what a number
names: an id with no document here is excused when its link carries the same number by a template of its own Registry.
- **What remains.** Where `tessr mint` grants a number that the tracker already gave to something else, a text such as
  `[KEP-3693](…/issues/3693)` cites the minted document, in silence. Without the rule the id is refused until then. The bare URL does the same with
  no id beside it, since the declaration says that this number is the Registry's.
- **What is gone.** The first contract also excused an id whose link leads to a URL nobody declared. The judge ran it: the next
  mint took such an id in silence, a mint on a branch turned the Default branch red, and a clone that had not fetched passed
  what a fetched one refused. That half is cut, and a pending id is now excused as an unknown one is. By reasoning, not by a run,
  the last two faults cannot arise.
- **What it costs.** 25 of 61 false findings go, not 44, and 23 of the 25 wait for the piece `several-folders`.
- **The prototype on this branch still follows the old rule**, section 10.

## 1. The need and its count

- Needs 1 and 20 of `needs.md`: documents cited by URL in 17 projects, by issue or pull request in 8, and an id refused
  although it is right, 61 findings in 8 projects.
- My own count, 2026-12-23: `python3 -I address_counts.py --list . > <file>`, then `python3 -I address_rules.py <file>`. It uses
  Tessera's markdown parser over the pinned clones, 3 to 10 minutes. It differs from `needs.md`, which counted patterns.
- Corrected after the review: the first count read URLs in raw HTML blocks, which Tessera reads as code (RUL-44). They held 176
  edges of `k8s-keps` and 2 dead URLs, which the figures here leave out.
- 2,345 URLs name a numbered document of the same repository, from another file, outside code. On 1,501 of their
  lines the id is not written, so nothing shows the citer today.
- By form: 1,387 the file on the host, 646 the issue or pull request, 186 a page of the site, 126 in other text.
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
`tessr check` reports the 4 links whose file has moved, such as `…/blob/master/active/0031-better-temporary-lifetimes.md`.

### B. A URL is a Citation

The same declaration, but the URL is a token: judged by the citations arm, rewritten when its number or path changes. For
Go's proposals, `https://golang.org/issue/n` with `n` an issue without a design would be `E-CITE-UNKNOWN`: 196 times there, 971
in six projects. To spare them B needs a state "issued elsewhere", for each number. It reads the same edges as A.

### C. The remote says it, with no key

The remote is `github.com/swiftlang/swift-evolution`, so `…/blob/<default branch>/<path>` is a path of the tree: GitHub's forms
are built in. The maintainer writes nothing. It reads 561 of the 738 file URLs of swift-evolution: 169 name the old branch, 8 the former
owner `apple`. It reads no `git.k8s.io` (13 edges), no `go.googlesource.com` (12), no number and no page (832 in markdown). A
fork's remote names the fork. And a repository that declared nothing gets new findings: rule 3 forbids it.

## 3. Compared

| | A. Declared, a link | B. Declared, a Citation | C. From the remote |
|---|---|---|---|
| Edges read, of 2,345 | 2,345 | 2,345 | 1,034; 1,438 if it knows the old branch names |
| True findings, dead links | 71 | 71 | 67 at most: rust-rfcs' 4 use the old branch name |
| Findings that nobody can repair | 0 | 971 | 0 |
| False findings removed, of 61 | 25 | 25 | none: it knows no Registry's number in a URL |
| Cost to the maintainer | 2 to 8 templates | the same, and a list of numbers | none |
| Who does not use it | pays nothing | pays nothing | gets new findings |
| A rename | the path is rewritten, the number is left | URLs edited by number | as A |
| The promise | not touched | not touched | not touched |

## 4. The rules, and what each finds

"True" means that I read the place, or that the script compared the path with the tree.

| Rule | True | False | Where |
|---|---|---|---|
| A path URL written as a link, whose path the tip does not hold | 71 | 0 | k8s-keps 59, cosmos-sdk 4, rust-rfcs 4, jabref 2, swift-evolution 2 |
| The same outside a link: **not judged** | 14 | 122 | 119 of the false in moj-modplatform, `…/environments/${name}.json`; 1 more is undecided |
| A fragment of a path URL: **not judged** | 2 | 0 | swift-evolution, cosmos-sdk; 194 land |
| A number with no document: **nothing** | – | 971 | ms-terminal 247, rust-rfcs 241, ember-rfcs 220, go-proposals 196, k8s-keps 61, jenkins-jep 6 |
| A page URL whose title is not the document's: **nothing** | 0 | 0 | none exists, so no rule |
| A URL at a commit or another branch: **nothing** | – | – | 210 name a path the tip does not hold; the tree cannot tell |
| A text that cites one Entry, a link that lands on another: **nothing** | 4 | 0 | below |

- Of the 71, git shows for 60 the present path of the renamed file. The finding does not print it: that needs a walk of
  the history. `tessr fix` repairs only a move of an Entry's file, as AC-518 states for a relative link.
- **A bare URL is read and never judged.** Judged, it would add 4 true findings in prose. It would also send a person to edit a
  document in the commit that moves it, which leaves the Entry unbound: only a link's destination is masked there.
- **The wrong pairs say nothing**, as RUL-200, point 6, rules. There are 4, all errors: `[SE-0366: Distributed Actor
  Isolation]` to the file of `SE-336`; `[RFC 192]` to `RFC-195`; `[KEP-5004]` to issue 5278; `[KEP 1790]` to the folder of 1710.
  The first contract refused them, `E-LINK-PAIR`. It is cut: no need counts them, only two are written in a form read today,
  and the code needed two points of a ruling changed. The owner can ask for it later; nothing here stands in its way.

**The id that is the text of a link.** With a dash, 235 ids have no document. 160 are slips' test data. For the other 75:

| Its link | Ids | Then |
|---|---|---|
| carries its own number by a template of its Registry | 25: k8s-keps 23, rust-rfcs 2 | no Citation, counted in one line; none of the 25 hides a defect |
| matches no template | 19, all of k8s-keps | `E-CITE-UNKNOWN`, as today: 10 name another project's document, and take a scope; 9 link a pull request with another number |
| carries another number, leads into the tree or inside the page | 2 | `E-CITE-UNKNOWN`, as today |
| none: prose, titles, templates | 29 | as today; 6 at least are real defects |

Read with a space, once RUL-210 is built, 146 more ids have no document, and the rule takes 97 of them out: 93 of rust-rfcs' 123, and 4 of ember-rfcs' 5.
All the ids that link to a declared number carry that number, so asking for it costs nothing.

An id **with** a document and a link that leads outside stays a Citation: 76 such ids, 72 right (35 in swift-evolution,
most to the review on the forum) and 4 wrong: "Winery's `ADR-0009`" and its neighbour in jabref, `KEP-3015` of another project twice in
k8s-keps. No rule I tried separates them: a fork's URL of swift-evolution has the shape of Winery's. Their remedy is ruled:
`winery::ADR-0009`, the scope declared `judged = false` (RUL-202.9).

## 5. Each project's lines

`GH` stands for `https://github.com`. Each line covers forms that occur in the clone. "Edges" counts
what these lines read of all that the script found, printed by `address_rules.py`.

| Project | `links.urls` | `registries.<key>.urls` | Edges |
|---|---|---|---|
| rust-rfcs | `GH/rust-lang/rfcs/blob/main/{path}`, the same with `master` | `GH/rust-lang/rfcs/pull/{n}`, `…/issues/{n}`, `https://rust-lang.github.io/rfcs/{n}-{title}.html` | 539 of 540 |
| ember-rfcs | `GH/emberjs/rfcs/blob/master/{path}` | `GH/emberjs/rfcs/pull/{n}`, `https://rfcs.emberjs.com/id/{n}-{title}`, `https://emberjs.github.io/rfcs/{n}-{title}.html` | 258 of 259 |
| go-proposals | `GH/golang/proposal/blob/master/{path}`, `https://go.googlesource.com/proposal/+/master/{path}`, `…/+/refs/heads/master/{path}` | `https://golang.org/design/{n}`, `…/design/{n}-{title}`, `https://golang.org/issue/{n}`, `https://go.dev/issue/{n}`, `GH/golang/go/issues/{n}` | 38 of 40 |
| swift-evolution | `GH/swiftlang/swift-evolution/blob/main/{path}`, with `master`, and `GH/apple/swift-evolution/blob/main/{path}` | none | 738 |
| k8s-keps | `GH/kubernetes/enhancements/tree/master/{path}`, `…/blob/master/{path}`, `https://git.k8s.io/enhancements/{path}` | `GH/kubernetes/enhancements/issues/{n}`, `https://kep.k8s.io/{n}` | 524 of 531 |
| jabref | `GH/JabRef/jabref/blob/main/{path}` | `https://devdocs.jabref.org/decisions/{n}-{title}.html` | 7 |
| slips | `GH/satoshilabs/slips/blob/master/{path}` | none | 41 |
| ms-terminal | `GH/microsoft/terminal/blob/main/{path}` | `GH/microsoft/terminal/issues/{n}` | 45 of 46 |

- **A branch renamed**: GitHub sends the old name on, so `master` stays right in rust-rfcs, ember-rfcs and swift-evolution, where 399 URLs
  still use it. It is one more line. The forwarding is known of GitHub, not run here.
- **A folder's URL** names its document in 249 of the 328 file URLs of k8s-keps written in Markdown, `…/tree/master/keps/sig-node/2371-cri-pod-container-stats`. A relative link
  to a folder is no edge today and stays none: the change would reach repositories that declare nothing.
- **`pull/{n}` is left out for k8s-keps**: a KEP takes its issue's number, and `[KEP-3937](…/pull/3938)` is right. The judge
  counted 258 such URLs: 4 carry a KEP's number, and name it rightly. Declared, it would add nothing there. In another project a
  wrong tracker makes wrong edges, with no finding.
- **Share of the places read**, measured on the prototype and judged: rust-rfcs 35 of 1,344 becomes 563 (41.9 %), ember-rfcs 25 of 607
  becomes 271 (44.6 %), go-proposals 7 of the 53 places that name a design becomes 31 (58.5 %; I had foreseen 47). All three pass the 40 %
  of "usable", and by the rule of `needs.md` none becomes good: the mint still gives a wrong number.

## 6. The choice, and what is wrong if it is wrong

**A.** It reads what B reads and refuses nothing that is right. It serves the hosts C cannot see, and costs nothing to who
does not declare it. RUL-200 already decided every question about a link: the kind, the two ends, history, debt, the rewrite.

If A is wrong, then in one of these ways: a maintainer declares a tracker whose numbers are not the documents'; a
mint gives a number that the tracker gave to something else, and a text cites the minted document; the same wrong number stands in a text and in its link. None gives a
number twice. The first two are silent, and the record says so.

**Smaller, if the owner wants less**: the two keys and the edges alone (sections 2.1 to 2.3 and 2.7 of the record). That
gives all the reading and none of the 71 and the 25.

## 7. Rulings to change

| Where | Old | New |
|---|---|---|
| RUL-200, point 1 | "a link's destination is still read as a path" | "a link's destination is still read as a path, or, where the configuration declares its template, as a URL that names a path or an Entry" |
| RUL-210, point 5 | "A false Citation is taken out by the directive of RUL-202." | the same, then "An id with no document is no Citation as the text of a link that carries its number by a template of its Registry." |

RUL-200's points 4 and 6, RUL-202 and RUL-206 stay as they are: a link keeps the two findings of its arm, the wrong pair keeps its
limit, and `E-CITE-UNKNOWN` still names no exemption in its `next:`. If the owner refuses the last row, section 2.5 of
the record and `AC-draft-4ba790-5` go, and the rest stands.

Sentences elsewhere that would change once it is built:
- ADR-7.2: "A link destination is a path, never a Citation", whose amendment lists relative links alone; and that a token
  with a space cited through "a link to its discussion" is refused on the first check, false where `urls` is declared.
- ADR-8.2: a destination with a scheme is never judged; which configuration is read; the outcome-only change; what a bump, a
  relocation and a declaration refuse beside them. "Exactly one verdict each" stays true: an excused id is no Citation.
- ADR-26.2.8: what starts the lazy fetch. ADR-30.2.5: a link whose destination is no shown node's file leaves the view, now a
  relative link alone.
- UG-15, the table of keys; UGD-7.1; UGD-20, the page of `E-CITE-UNKNOWN`. AC-517 stays: its fixture declares no key.

## 8. What the prototype must prove

1. The seven criteria, on their fixtures. The rewrite waits for AC-518, which is not built: the prototype builds both.
2. On `rust-rfcs`, `ember-rfcs`, `go-proposals` and `swift-evolution` with the lines of section 5: the edges of the table less those of
   the documents each configuration leaves out, each difference explained, and the dead links, exactly 4, 0, 0 and 2.
3. On `k8s-keps`, over the build of `several-folders` if it exists, else `sig-node` alone: the ids no longer refused.
4. On `jabref`, `slips` and `ms-terminal`: no new finding but jabref's 2 dead links.
5. On `govuk-aws` with no key: the same bytes as main, and a warm check within the spread of ten runs of main. With the keys on
   `k8s-keps`: the first check at most 10 % slower.
6. The replay again of the windows of the four projects of point 2: no commit refused that main accepts, but for a dead link.

What a builder will meet: `WrittenLink` holds neither a link's text nor the uses of a reference, and the rule of section 2.5
needs both; and the scan of a file is cached by its content, so its key must hold the templates.

## 9. Left out

- `#n`, `GH#n`, `RFC #n` and `owner/repo#n`: the piece `spelling`. They are most of the 6,969.
- URLs with a site's own path rules, a path in a query (`?path=…`), and fragments of a site's pages: `site-links`.
- Another repository's documents by URL: a scope does it (ADR-33).
- `init` proposing the lines from the URLs it counts. It would be cheap and is the next thing to ask of `first-minute`.
- `tessr brief <URL>`: useful to an agent that is handed a link, and no trial needed it.
- slips' two reserved numbers and k8s-keps' 15 proposals named in prose: a link, or a directive.

## 10. Left for the tester and the builder who land it

**The prototype follows the old rule of the id.** Until it is changed, on this branch:
- `[NOTE-2](https://other.example/2)` is excused, and must be refused;
- a pending id is refused, `E-CITE-PENDING`, and must be excused when its link carries its number;
- `[words][NOTE-42]` is refused at its use, and must be excused as its definition is.

The tests of `AC-draft-4ba790-5` state the old rule too: `NOTE-41` moves to the refused, `NOTE-3` to the excused, and a retired id has no
finding (`test_the_seven_ids_…` awaited one). The recorded outputs of `AC-draft-4ba790-7` stay.

**Four planted faults that no test catches:**
1. the new path written raw, with no `%XX`: only the tests of `tessr fix` hold it, red until AC-518. A registry move into a folder
   such as `docs/é +n` would hold it today;
2. a folder's URL rewritten to a file that is no `README.md`: section 2.4 of the record leaves it and refuses it;
3. an id in a link in a table cell no longer excused: `AC-draft-4ba790-5` now says it;
4. a directive that counts a bare URL which one configuration alone reads: it takes the URL out only where both read it.

**A number of more than 4,300 digits** in a URL stops every `check`, `E-ENGINE-INTERNAL`. Such a URL must match no template, and one line of
`AC-draft-4ba790-2` must say so. An id that long does the same on main, by another line: a defect of its own.

**Not run by anyone**: k8s-keps' dead links and first check, ms-terminal, the replay of swift-evolution.
