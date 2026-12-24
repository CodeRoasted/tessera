# Review of `address-citation`

Read: the design, `ADR-draft-4ba790-1`, `AC-draft-4ba790-2` to `AC-draft-4ba790-7`, at f02bd7b5. "Run" means that I ran it on
2026-12-23; "read" means the source or the record named. A severity is `blocks`, `repair` or `remark`.

**Verdict.** Design A stands. Six points block the tests; each is settled in the contract, without a redesign.

## 1. What blocks

| # | The sentence | What it meets | What settles it |
|---|---|---|---|
| 1 | 2.4: "An id with no document whose link leaves the repository is no finding." | **A mistake that the tree can prove passes.** `[NOTE-40](…/issues/41)`: the Registry's own template reads 41, the text says 40. Today it is `E-CITE-UNKNOWN`; under 2.4 the URL matches no `links.urls` and lands on no Entry, so it is silent. The design's own table says "leads to its own number's URL"; the record dropped that. `AC-draft-4ba790-5` holds no such line. | When the URL matches a template of the id's Registry, its number must be the id's, else `E-CITE-UNKNOWN`. Run over the list: it costs nothing. All 122 ids that link to a declared number carry it (`k8s-keps` 23, `rust-rfcs` 2 + 93, `ember-rfcs` 4). Add the line to the criterion. |
| 2 | 2.4: "an id with no document" | **Which verdicts are excused?** An id has no document here also when it is `E-CITE-REMOVED`, `E-CITE-PENDING`, `E-CITE-PROVISIONAL`, `E-CITE-RELEASED` or `E-CITE-STALE`. Read widely, a deleted record cited beside its issue goes silent. The criterion tests a number never granted, and no other. | "Whose verdict would be `E-CITE-UNKNOWN`, and no other." One line of the fixture for a removed id, a pending one and a provisional one, each still refused; one for `[NOTE-40.scope](…)` and one for a padded id. |
| 3 | 2.1: "Read from the Default branch", for the reason that a URL "can take a finding away" | **It also adds findings, and ADR-8.2 forbids what follows.** That section wants a pull request to get "the verdict the default branch will give once it lands, never a green that the merge turns red". Declaring `links.urls` passes on its branch, then `main` is red: 61 dead URLs in `k8s-keps`, 77 in all, and the pairs. `AC-draft-4ba790-3` asserts that green ("neither key changes a finding"). The key both loosens and tightens, so neither rule of ADR-8.2 fits, and the removal of a template is not decided either. | Split it: the tree's templates are read for `E-LINK-TARGET`, `E-LINK-ANCHOR` and `E-LINK-PAIR`; the excuse of 2.4 is read from the Default branch. Say what a removal does, and how the first landing over dead URLs goes (`citations.debt`, or `check_links = false`). |
| 4 | the same, for `registries.<key>.urls` | ADR-8.2 reads a loosening key "from a branch only for a Registry that branch declares". A new Registry with its `urls`, declared on a branch, is judged by its own table; the last line of `AC-draft-4ba790-3` says that it is not. | Except the Registry that the branch declares, and test it. |
| 5 | 2.3: "`tessr fix` rewrites the path in the URL … and an act of Tessera that renames a file does too", bare URLs included | **It breaks the proof that a moved file is the same Entry** (ADR-5.2, AC-212). `masked_form` masks the destinations of links and definitions, nothing else. Run: after such a rewrite the two forms are equal for an inline link and a definition, and differ for a URL bare in prose, `<https://…>` and `<a href>`. So `registry move` ends in `E-MOVE-IDENTITY`, `next: report this file to the Tessera maintainers` (`prove_same_entry`), and a move by hand with `tessr fix` in one commit leaves the Entry unbound. Documents that hold their own URL are common: 1,350 URLs, of every form. | Either a bare URL is never rewritten and its `next:` says to correct it by hand, or the masked form also masks it, which changes ADR-6.2, UGD-8.3 and the cached ids. I recommend the first. Test an Entry that moves and holds its own bare URL. |
| 6 | 2.2: "the Knowledge base file list[s] it as [it] list[s] a relative link" | **ADR-30.2.5 is not read.** A link "whose destination is no shown node's file" leaves the view, and a view that declares no `dangling` then blocks. As links, every declared URL to a source file, a folder or a withheld Entry is one, so an export that passes today is refused `E-KB-DANGLING`. For a bare URL, `remove` and `redact` have no link text to leave. A number URL of a withheld Entry is no path, so the residue gate misses it. | Say what a view does with a URL to a shown Entry, a withheld one and no Entry, in each of the four policies, for a link and for a bare URL. A criterion on the fixture of AC-329. |

## 2. What must be repaired

| # | The sentence | What it meets | What settles it |
|---|---|---|---|
| 7 | 2.2: "a URL written bare" | Where it ends is not said. `see <blob>docs/x.md.` would be read with its full stop and refused `E-LINK-TARGET`. Run: `k8s-keps` has 22 bare GitHub file URLs followed by punctuation, its own and others'. The count script trims by GitHub's rule; the record does not, and no criterion ends a bare path with a full stop or a parenthesis. | State the script's rule (`trim`) in 2.1; lines ending `.`, `,` and `)`. |
| 8 | 2.2: "the folder a template's fixed last part closes … names the Entry" | A relative link to that folder is no edge (ADR-7.2: a destination that "resolves to the document"; ADR-30.2.5: a folder's link "is no Citation of the Entry"). One target, two answers by spelling. 429 of 511 file URLs of `k8s-keps` rest on it. | Extend it to relative links as a ruling to change, or say why they differ. |
| 9 | 2.1: `{path}` | A trailing `/` is not decided: `…/tree/main/plans/7-cache/` (one in `k8s-keps`), nor `..`, `//`, nor an empty path (`…/tree/main/`). | "Read as `resolve` reads a path from the root", and one line of the fixture with a trailing slash. |
| 10 | 2.3: a fragment "is judged as a relative link's" | On a markdown URL, GitHub's `?plain=1#L10`, `#:~:text=…` and `#user-content-…` are right and would be `E-LINK-ANCHOR`. Seen in seven clones, always to another repository or a commit, so not one false finding today. Gitiles and GitLab also make other anchors than GitHub. | On a URL, `#L…` and `#:~:` are not judged, or the cost is accepted in section 4. |
| 11 | 2.4: `E-LINK-PAIR`, "at the id" | Not said: is it of C4 or C5? With `check_links = false`, which `init` drafts over a folder that holds dead links, is it judged? In history? Under `--changed`? With `[[ignore]]`? | It is a finding of C5, so all of its limits hold. One line for `check_links = false`, one for history. |
| 12 | `AC-draft-4ba790-6`: `link docs/notes/0002-<title>.md` | From `docs/notes/0005-*.md` that text, pasted, is a dead relative link: the `next:` leads to `E-LINK-TARGET`. The fixture is at the root alone, where both spellings agree. | The path relative to the citing file, tested from a file in a folder. |
| 13 | 2.4: the excused id | Its other readers are not decided: its `to` and `code` in `system graph` (AC-323); in a view, a Citation whose `to` is `null` leaves it and blocks (ADR-30.2.5); the editor's token (AC-217). Does it still start the lazy fetch (ADR-26.2.8)? If it does, 44 ids make each `check` fetch, for ever. | Its place in each answer, and no fetch started by an excused id alone. |
| 14 | 2.4: "matches no template of `links.urls`" is taken as "leaves the repository" | A URL of this repository in a form nobody declared counts as outside: a commit, another branch, `raw.`, a former owner. `[KEP-9999](…/blob/<commit>/…)` passes. None occurs in the clones. | Accept it in section 4 in one sentence, or excuse nothing when no `links.urls` is declared. |
| 15 | Design, section 7: "RUL-210 stay[s] as [it is]" | RUL-210.5 says "A false Citation is taken out by the directive of RUL-202", and ADR-7.2 says that an id cited through "a link to its discussion" is "refused `E-CITE-UNKNOWN` on the first check". ADR-8.2 gives C4 "exactly one verdict each". All three become false for a Registry with `urls`. RUL-202.11 sends an id of another numbering to a Scope; 2.4 is a second way. | Add them to the table of rulings and to the list of sentences. |
| 16 | "The promise is not touched" (design); "An id excused today can bind tomorrow" (record, section 4) | True of the Ledger. But today `check` keeps an unknown id out of the tree, and now the text holds ids that the next `mint` can grant to another document. It is real: `[KEP-666]` and `[KEP-2962]` of `k8s-keps` name documents of `lws` and `spark-operator`, and the two `KEP-3015` beside them already bind wrong. | The first lines of the design say it. |
| 17 | 2.1: "a branch, a former repository name … one more template" | Two templates of `links.urls` with one text before `{path}` are "refused", but is `https://GIT.example/` the same text as `https://git.example/`? Is the longest text chosen among all templates, or among those that match? | "Among those that match", hosts compared folded. |
| 18 | `AC-draft-4ba790-4`: the rewrite | It tests a path that needs no encoding. `ms-terminal` holds `%23754%20-%20Cascading…`: written back raw, `#` starts a fragment. | A renamed file whose new name holds `#` and a space, and the bytes expected. |
| 19 | `AC-draft-4ba790-7`: "byte for byte, the output of the build before the keys" | No suite holds that build. | Golden files committed before the change, or the judge's comparison, named as his. |
| 20 | `AC-draft-4ba790-2` | The scan of a file is cached by its content. A build that forgets the templates in the key answers from the old cache. | "After the templates land, in the same clone, with the index kept." |

## 3. Remarks

- Section 5 gives the figures of the script's wider patterns, not of the lines beside them. Run with the lines as written:
  `rust-rfcs` 539 of 540 (`blob/HEAD`), `ember-rfcs` 258 of 259 (`issues/`), `go-proposals` 38 of 40 (`/issues/`), `k8s-keps` 700
  of 707 (`kubernetes/features`, `features.k8s.io`), `ms-terminal` 45 of 46 (`master`); the three others in full.
- A host that puts the path in its query (`?path=/docs/x.md&version=main`) cannot be declared, and a template that tries
  reads the rest as the path. One sentence, or refuse a `?` before `{path}`.
- A file URL names the tip of a branch, and is judged against the Judged tree. On a release branch the two differ.
- 2.2 reads an image, but the text of a badge, `[![NOTE-40](…)](…)`, is the text of two links. Say which one counts.
- `E-IGNORE-UNUSED`: a directive on a line that holds only a URL is refused until the template lands. It follows from RUL-202.6.
- The new keys enter schema 15 without a bump (RUL-205.1). The record could say so.
- `E-LINK-PAIR` asks more than needs 1 and 20 count: 4 links in 3 projects. It is true each time, and the design can drop it.

## 4. Checked, and sound

- **The counts.** Run again (3 min 19 s): 2,521 edges by form 1,563, 646, 186 and 126; 1,677 alone; 1,350 of themselves; 77 dead
  in markdown and their six projects; 971 numbers; 235 and 146 ids; 44 and 102 excused; 195 fragments land and 2 are dead. All agree.
- **Five claims against the clones.** The 4 dead URLs of `rust-rfcs` and the 2 of `swift-evolution`, by the declared lines; the
  wrong pairs, 4 links and 15 ids; Winery's two ids; `[KEP-3937]` to `pull/3938`; `KEP-3015` twice to `kubeflow/trainer`.
- **URL shapes.** Number URLs with `/files`, `/files#…`, `#issuecomment-…` and a final `/` match. `http`, `git.k8s.io` and
  `go.googlesource.com` match. `%2B%2B` decodes to its file. A commit never matches a branch's line. In the six clones I
  searched, `www.github.com` names none of their own documents, so comparing the host exactly costs nothing there.
- **Who declares nothing.** No question at `init`, no required key. AC-167, AC-175 and AC-517 stay true: their fixtures declare none.
- **The kind `link`** follows RUL-200.2, RUL-200.3 and ADR-7.2 in every reader but the view. The old sentences of RUL-200 are quoted right.
