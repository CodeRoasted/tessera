# ADR-draft-4ba790-1 — The URL of a document: declared by its Registry, read as a link, never a Citation

## 1. Context

Most projects that number their documents cite them by URL: the file on the host, the page of the published site, the
issue or pull request the number came from. Tessera reads a relative link to an Entry's document as an edge
(RUL-200) and reads a URL nowhere, so `tessr brief` leaves those citers out, `tessr check` says nothing of a URL whose
file is gone, and a rename breaks it in silence.

The same blindness refuses true text. In `[KEP-3693](https://github.com/kubernetes/enhancements/issues/3693)` the id
has no document yet and the link says where it lives, but the id is `E-CITE-UNKNOWN`.

The figures below were counted on 2026-12-23 over the pinned clones of thirty public repositories, 13 of them numbering
documents. They count every numbered document of a repository as an Entry, which one configuration cannot always reach.

## 2. Decision

Proposed, not built: every point of this section.

### 2.1. Two keys say where the documents are

A repository declares URL templates. Tessera knows no host: it reads a URL by a declared template or not at all.

| Key | Says | Placeholders | Example |
|---|---|---|---|
| `links.urls` | where the files of the tree are served | `{path}`, once, at the end | `https://github.com/rust-lang/rfcs/blob/main/{path}` |
| `registries.<key>.urls` | which URLs carry an Entry's number | `{n}` once, `{title}` at most once | `https://github.com/rust-lang/rfcs/pull/{n}` |

- **Both are lists**, empty by default. A branch, a former repository name and a second site are each one more template,
  written out: `…/blob/master/{path}` beside `…/blob/main/{path}`.
- **How a URL matches.** `http` and `https` are one scheme and the host is read in any letter case; the rest is compared
  exactly. `{path}` is the rest of the URL up to `?` or `#`, percent-decoded. `{n}` is a run of digits, leading zeros
  allowed, read as an integer. `{title}` is any run without `/`, `?` and `#`, and is never compared. After the last
  placeholder's text a URL ends, or goes on with `/`, `?` or `#`: `…/pull/810/files` carries 810.
- **One reading.** The template with the longest text before its first placeholder wins. Two templates with the same such
  text are refused, unless they stand in one Registry's list, where both read the same number.
- **What is refused.** Another placeholder, a missing one, a template that is no `https://` URL, and
  `registries.<key>.urls` on a File registry.
- **Read from the Default branch**, as `links.untracked` is (ADR-1.2), since a declared URL can take a finding away.

### 2.2. A URL that names an Entry is a link edge

- **An edge of the kind `link`, as RUL-200.2 defines it**, never a Citation. `brief`, the citers and cites answers, both
  doors, the graph answer and the Knowledge base file list it as they list a relative link.
- **What it lands on.** A `links.urls` URL names a path, and is an edge to the Entry whose document is at that path. It
  is one too when the path is the folder a template's fixed last part closes: under `{n}-{title}/README.md`, the
  URL of the folder names the Entry. Its fragment names a heading's node as a relative link's does. A
  `registries.<key>.urls` URL names the Entry of its number, and its fragment is not read.
- **Where it is read.** In a markdown file, outside code: a link, an image, a reference definition and a URL written
  bare. In front matter and in any other text of the Citation scope: every URL. A directive takes its line out.
- **Listed once and between two entries.** The two limits of RUL-200 hold: no edge inside one Entry, and none beside a
  Citation of the same Entry in the link's own text.
- **A URL of a commit or of a branch no template names is elsewhere**: it names a past or another text.

### 2.3. What is judged

| The URL | Written as a markdown link, definition or bare URL | In code, front matter or another text |
|---|---|---|
| names a path the judged tree holds | lands; its fragment is judged as a relative link's | not judged |
| names a path the judged tree does not hold | `E-LINK-TARGET`; a stale fragment is `E-LINK-ANCHOR` | not judged |
| carries a number with no document | nothing | nothing |
| carries a number with a document, under another title | an edge, and nothing else | the same |

- **The two findings are those of a relative link**: `check_links = false`, history, debt, `links.untracked` and
  `--changed` apply to them as built. The message names the URL and the path it was read as.
- **`tessr fix` rewrites the path in the URL** where it rewrites a relative link's (RUL-200.5), and an act of Tessera that
  renames a file does too. It changes the text `{path}` stands for, and no other byte. A URL that carries a number is
  never rewritten: the number did not move.

### 2.4. An id that is the text of a link

These two rules read an id whose Registry declares `urls`, in the text of a link, a reference or a definition's label.

- **An id with no document whose link leaves the repository is no finding.** The link leaves when its destination is an
  `http` or `https` URL that no template of `links.urls` matches and that lands on no Entry. `tessr check` counts such
  ids in one line, and `--json` lists each. Everywhere else the id stays `E-CITE-UNKNOWN`.
- **An id with a document stays a Citation of it**, wherever its link leads.
- **A text that cites one Entry and a link that lands on another is refused**, `E-LINK-PAIR`, at the id. The text cites
  at least one Entry of the Registry, the destination, relative or a URL, lands on an Entry of it in another file, and no
  id of the text is that Entry or a node of it. Its `next:` names both repairs, so `tessr fix` plans none.

## 3. Why

- **An edge and not a Citation**, for RUL-200's reasons, and one more: a number that an issue tracker gives is no
  number of the Ledger. 971 URLs carry a number with no document, in 6 repositories. Such a number is an
  issue, or a proposal that never landed, and the tree cannot tell it from a mistake. Judged as citations they are 971
  findings that no writer can repair.
- **Declared and not derived.** The remote of a clone can be a fork or a mirror, a tracker can live in another
  repository, as Go's does, and short hosts such as `kep.k8s.io` are in no remote.
- **A path is judged, since the tree knows it.** 77 URLs written in markdown name a path the tip does not hold, in 6
  repositories: each was compared with the tree, and none is a placeholder. Of the 127 in other text, 122
  are templates and test data, 119 of them in one repository.
- **An id whose link leaves the repository says where it lives.** 44 of 61 such false findings go. Each of the 44
  was read, and none hides a defect.
- **A pair that disagrees is an error of the writer.** The clones hold four, all true: `SE-0366` in the text of a link to
  `SE-336`'s file is one. None is false.

## 4. Consequences

- **1 677 edges that nothing shows today**, of the 2 521 that name a document: the other 844 stand on a line that
  already holds the id.
- **What breaks if this is wrong.** A template for a tracker that numbers something else makes an edge to the wrong
  document, and no finding says so: a maintainer who declares `pull/{n}` where the number is the issue's gets it. The
  number is granted by nobody here, so no Ledger changes and no number goes to two documents.
- **An id excused today can bind tomorrow.** `KEP-969` of another project is no finding while no document holds 969.
  The day one does, it cites that document in silence, as any id of another numbering does. The remedy is a scope
  declared as not judged (ADR-33.2.3).
- **A wrong id in the text of a link to a forum or an issue passes.** The count `check` prints is what shows it.
- **Two ids of another project keep their wrong Entry** in `jabref`, and two in `k8s-keps`: with a document, the id is
  read as this repository's, whatever its link.
- **A stale URL in front matter or source text is found by nobody**, as today.

## 5. Alternatives rejected

- **A URL read as a Citation**: 971 findings that no writer can repair, and a rewriter that edits URLs by their number.
- **The URLs derived from the remote, with GitHub's forms built in**: no key to write, 832 edges by number and by page
  lost, and new findings in a repository that declared nothing.
- **A finding, or a notice, for a number with no document**: 971 lines, and nothing in the tree tells which would be a defect.
- **Judging the title in a page's URL.** None of the clones holds a page URL whose title is stale.
- **An id cites nothing when its link leaves the repository**, with a document or not: it would free the 4 wrong ids and
  lose 72 true citations, most of them links to a review or to a pull request.
- **Reading a URL at a commit as an edge**: 24 name a document, at a text that may differ from today's.
- **`{branch}` as a placeholder**: a second list to declare what a second template says.

## 6. Acceptance criteria

- AC-draft-4ba790-2 — A URL that a declared template matches is a link edge to the Entry it names, in every reader
- AC-draft-4ba790-3 — The two keys that declare URLs have one grammar, and each wrong value is refused with a next line that works
- AC-draft-4ba790-4 — A URL into the tree is judged as a relative link is, and a URL that carries a number is judged by nothing
- AC-draft-4ba790-5 — An id with no document is no finding as the text of a link that leaves the repository, and check counts it
- AC-draft-4ba790-6 — A link whose text cites one Entry and whose destination lands on another is refused
- AC-draft-4ba790-7 — A repository that declares no URL gets the same bytes from every command
