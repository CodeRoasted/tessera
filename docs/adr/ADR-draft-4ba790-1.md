# ADR-draft-4ba790-1 — The URL of a document: declared by its Registry, read as a link, never a Citation

## 1. Context

Most projects that number their documents cite them by URL: the file on the host, the page of the published site, the
issue or pull request the number came from. Tessera reads a relative link to an Entry's document as an edge
(RUL-200) and reads a URL nowhere, so `tessr brief` leaves those citers out and `tessr check` says nothing of a link whose
file is gone.

The same blindness refuses true text. In `[KEP-3693](https://github.com/kubernetes/enhancements/issues/3693)` the id
has no document yet and the link says where it lives, but the id is `E-CITE-UNKNOWN`.

The figures below were counted on 2026-12-23 over the pinned clones of thirty public repositories, 13 of them numbering
documents. They count every numbered document of a repository as an Entry, which one configuration cannot always reach.

## 2. Decision

Proposed, not built: every point of this section. The rewrite of section 2.4 is built with the one of RUL-200.5.

### 2.1. Two keys say where the documents are

Tessera knows no host: it reads a URL by a template the configuration declares, or not at all.

| Key | Says | Placeholders | Example |
|---|---|---|---|
| `links.urls` | where the files of the tree are served | `{path}` once, at the end | `https://github.com/rust-lang/rfcs/blob/main/{path}` |
| `registries.<key>.urls` | which URLs carry an Entry's number | `{n}` once, then `{title}` at most once | `https://github.com/rust-lang/rfcs/pull/{n}` |

- **Both are lists**, empty by default, and enter the schema in use with no bump (RUL-205). A branch, a former
  repository name and a second site are each one more template, written out.
- **A template is well formed** when it begins `https://`, names a host and a `/` with no placeholder before that `/`,
  holds no `?` and no `#`, and has at least one character between `{n}` and `{title}`. Anything else is refused
  `E-CONFIG-SCHEMA`, its `next:` showing a right value. `registries.<key>.urls` on a File registry is refused `E-CONFIG-SEMANTIC`.
- **How a URL matches.** `http` and `https` are one scheme, the host is compared in any letter case, and the rest exactly.
  - `{path}` is the rest of the URL up to its first `?` or `#`.
  - `{n}` is a whole run of ASCII digits, leading zeros allowed, read as an integer.
  - `{title}` is one or more characters other than `/`, `?` and `#`. It is compared with nothing.
  - After the end of a template that holds `{n}`, the URL ends or goes on with `/`, `?` or `#`: `…/pull/810/files`
    carries 810.
- **One reading.** Among the templates that match, the one with the longest text before its first placeholder is read. Two
  templates whose text before the first placeholder is equal, their hosts in lower case, are refused
  `E-CONFIG-SEMANTIC`, unless both stand in one Registry's list, where they read the same number.
- **A path is read as a relative link from the repository's root is**: percent-decoded, `.`, `..` and doubled `/`
  resolved, a final `/` dropped. The empty path is the root, a folder that every tree holds.

### 2.2. Where a URL is read

- **As a link**, in a markdown file: the destination of an inline link, an image or a reference definition, wherever a
  relative one is read. A URL inside such a link's text is not read beside it.
- **As a bare URL**, everywhere else in the Citation scope: in a markdown file outside code, raw HTML blocks and links, an
  autolink `<https://…>` and an inline HTML attribute included, and in front matter and any text read whole.
- **Where a bare URL ends.** It runs from `http://` or `https://` up to whitespace or one of ``< > " ` [ ] { } | \ ^``. Then
  each last character that is one of `? ! . , : * _ ~ ' ;` is dropped, and a last `)` while the URL holds more `)` than `(`.
- **A directive takes the URLs of its line out**, and a URL that a template matches is something it takes out (RUL-202.6).

### 2.3. A URL that names an Entry is a link edge

- **An edge of the kind `link`, as RUL-200.2 defines it**, never a Citation. Every reader lists it as it lists a relative
  link, by the templates of the configuration it reads; `tessr find --follow` once it walks links.
  - `brief`, the citers and cites answers and both doors keep RUL-200's two limits: no edge inside one Entry, and none
    for a link whose own text cites the same Entry.
  - The graph answer keeps neither: it lists every URL of an Entry's document that names an Entry. An item's
    `destination` is what it is for a relative link, the range of bytes of the URL as written, and so it is in an export.
- **A path URL** names the Entry whose document is at the path. When the path is a folder that holds a `README.md` which is an
  Entry's document, it names that Entry. A fragment that is a heading's anchor names the heading's node; any other
  fragment is left out, and the edge is to the Entry.
- **A number URL** names the Entry of its number, of the Registry whose list holds the template. Its title and its fragment
  are not read.
- **A URL that names no Entry is no edge**, and no answer lists it.
- **A folder's URL is an edge where a relative link to that folder is none** (ADR-7.2). The host shows the `README.md` in both
  cases; the relative link keeps its reading, since the change would reach every repository, a declared URL or none.

### 2.4. What is judged, and what is rewritten

- **Only the path of a path URL written as a link.** Where the Judged tree holds no such file and no such folder, it is
  `E-LINK-TARGET`, a finding of C5 as a relative link's is: `check_links = false`, history, debt, `links.untracked` and
  `--changed` hold.
- **Nothing else has a finding**: a number with no document, a title that is not the document's, a fragment, a bare URL.
- **A rewriter rewrites the path of a path URL where it rewrites a relative link**: `tessr fix` for a link left dead by a
  move git proves (RUL-200.5), and an act of Tessera that renames a file. The URL of an Entry's folder is rewritten to
  the new file's folder where that file is a `README.md`, and is otherwise left and refused.
- **The bytes written** replace the text `{path}` stands for, and no other. Each byte of the new path other than `A` to `Z`,
  `a` to `z`, `0` to `9`, `-`, `.`, `_`, `~` and `/` is written `%XX`, in capitals.
- **A bare URL and a number URL are never rewritten.**

### 2.5. An id that a link places elsewhere

An id is **named elsewhere** when all of this holds:
1. its verdict would be `E-CITE-UNKNOWN`, and no other;
2. its Registry declares `urls`;
3. it stands in the text of a link: an inline link, a reference, or the label of a reference definition. The alternative
   text of an image alone is none; that of an image inside a link is the link's text;
4. the destination is an `http` or `https` URL that either matches a template of the id's Registry and carries the id's
   own number, or matches no template of the configuration.

- **It is no Citation and no finding, for every reader**, as a token of a scope that is not judged is: no edge, no token
  in the editor, no item of the graph answer. It starts no fetch by itself. Its bytes stay as written.
- **`tessr check` counts it**, in one line before the stamp, after the `untracked links:` line, its nouns agreeing with their
  counts, and lists it in `--json`
  under `named_elsewhere`.
- **In a history file nothing changes**: no id of it is judged.
- **An id with a document stays a Citation of it**, wherever its link leads.

### 2.6. Which configuration is read

- **The gate reads both, where they differ.** C4 and C5 judge a tree with the two keys as its own configuration writes
  them, and again as the Default branch's does. A finding that either gives stands, and `--changed` then judges the full
  tree. The stamp's `configuration:` line, which `--verbose` prints, ends
  `; both configurations read for <key>, <key>`, after any other words of that line, naming the keys that differ,
  `links.urls` first and the registries by key. In `--json`, `configuration` holds them as the list `both`. The short
  stamp says nothing of them. The `urls` of a
  Registry that the Default branch does not declare are the tree's in both readings.
  - *A template added to `links.urls`* shows its dead links on the branch that adds it.
  - *A template added to `registries.<key>.urls`* places no id elsewhere until it has landed.
  - *A template removed* ends its excuses on the branch, and its findings once the removal has landed.
- **A change of either key lands apart** from a bump, a relocation, a form change and a declaration, refused beside them as
  a change of `links.untracked` is. The `urls` of a Registry that a commit declares are part of its declaration.
- **The first landing over dead links** has two ways: repair them first, or list their files as debt in the same commit. A
  tree that differs from the Default branch's commit only in `.tessera/registries.toml`, and there only by templates
  added to `links.urls` and entries added to `citations.debt`, is judged with its own debt entries for the findings
  that its added templates alone give.

### 2.7. A view of the Knowledge base

- **A URL never leaves a view.** Its bytes stay as written under each of the four policies of `dangling`, as they do for a
  URL no template matches. An export lists a URL's edge when both its ends are shown nodes, and otherwise drops the edge
  in silence: no `E-KB-DANGLING`, no card.
- **The residue gate is unchanged** (ADR-30.2.5): a link whose URL ends with a withheld document's path still refuses the
  export, `E-KB-RESIDUE`. A number URL and a bare URL of a withheld Entry are published, as they are without this record.

## 3. Why

- **An edge and not a Citation**, for RUL-200's reasons, and one more: a number that an issue tracker gives is no
  number of the Ledger. 971 URLs carry a number with no document, in 6 repositories. Such a number is an issue, or a
  proposal that never landed, and the tree cannot tell it from a mistake.
- **Declared and not derived.** The remote of a clone can be a fork or a mirror, a tracker can live in another
  repository, as Go's does, and short hosts such as `kep.k8s.io` are in no remote.
- **A path is judged where a person clicks it.** 71 links name a path the tip does not hold, in 5 repositories, and none is a
  placeholder. Outside a link, 137 more do: 14 are stale, 122 are templates and test data, and 1 is not decided.
- **A bare URL is not judged, so that a move stays provable.** A moved file is the same Entry when its bytes are equal once
  its links' destinations are masked (ADR-5.2). A bare URL is not masked: rewritten, by a tool or by the hand a refusal
  sends, in the commit that moves its document, it would leave the Entry unbound.
- **An id whose link leads elsewhere says where it lives.** 44 of 61 such false findings go. Each of the 44 was read, and
  none hides a defect.
- **Both configurations are read** because the keys add findings and take some away: each reading alone gives a branch a green
  that its merge turns red.

## 4. Consequences

- **1 501 edges that nothing shows today**, of the 2 345 that name a document: the other 844 stand on a line that
  already holds the id.
- **What breaks if this is wrong.** A template for a tracker that numbers something else makes an edge to the wrong
  document, and no finding says so: a maintainer who declares `pull/{n}` where the number is the issue's gets it. The
  number is granted by nobody here, so no Ledger changes.
- **An id excused today can bind tomorrow.** `[KEP-666]` names a document of another repository, and no finding says that
  it is not one of this one. Today `check` keeps such an id out of the tree; with this record a later grant or adoption of 666
  makes it a Citation of the new document, in silence. The remedy is a scope declared as not judged (ADR-33.2.3).
- **A wrong id passes when its link leads to an undeclared URL**, one of this repository at a commit or under a form nobody
  declared included. The count `check` prints is what shows it.
- **Four ids of other projects keep a wrong Entry**, two in `jabref` and two in `k8s-keps`: with a document, an id is read as
  this repository's, whatever its link.
- **A debt entry can be paid by a landing.** A file listed for ids that are then named elsewhere is `E-DEBT-STALE`, which
  `tessr fix` removes, as after a pattern added to `links.untracked`.
- **A stale URL outside a link is found by nobody**, and a dead fragment of a URL either, as today.
- **A link names the tip of a branch and is judged against the Judged tree.** On a release branch the two can differ.

## 5. Alternatives rejected

- **A URL read as a Citation**: 971 findings that no writer can repair, and a rewriter that edits URLs by their number.
- **The URLs derived from the remote, with GitHub's forms built in**: no key to write, 832 edges by number and by page
  lost, and new findings in a repository that declared nothing.
- **A finding, or a notice, for a number with no document**: 971 lines, and nothing in the tree tells which would be a defect.
- **A finding for a text that cites one Entry and a link that lands on another.** The clones hold four such links, all
  errors, in three repositories. It is no part of the need counted, and it would lift a limit that RUL-200.6 states.
- **Judging the fragment of a URL.** 194 land and 2 are dead. A host reads `?plain=1#L10` and `#:~:text=` where the file has no
  such anchor, and some hosts name a heading by another rule.
- **Judging a bare URL, or masking it in the proof of a move.** The first is section 3's; the second changes what every
  recorded identity is computed from (ADR-6.2).
- **A URL that leaves a view as a link does.** Every link to a source file would block an export that passes today.
- **An id cites nothing when its link leaves the repository**, with a document or not: it would free the 4 wrong ids and
  lose 72 true citations, most of them links to a review or to a pull request.
- **Reading a URL at a commit as an edge**: 24 name a document, at a text that may differ from today's.

## 6. Acceptance criteria

- AC-draft-4ba790-2 — A URL that a declared template matches is a link edge to the Entry it names, in every reader
- AC-draft-4ba790-3 — The two keys that declare URLs have one grammar, and each wrong value is refused with a next line that works
- AC-draft-4ba790-4 — A link to a URL into the tree is judged by its path alone and rewritten with its file, and every other URL is left alone
- AC-draft-4ba790-5 — An id with no document is no Citation as the text of a link that places it elsewhere, and check counts it
- AC-draft-4ba790-6 — A URL never leaves a view, and an export lists its edge only between two shown nodes
- AC-draft-4ba790-7 — A repository that declares no URL gets the same bytes from every command
- AC-draft-4ba790-8 — The gate reads the two URL keys as the judged tree and as the default branch write them, and a finding of either stands
