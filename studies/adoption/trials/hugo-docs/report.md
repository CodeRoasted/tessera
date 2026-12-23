# `hugo-docs`: gohugoio/hugoDocs, a documentation site with no numbered document

**Verdict: none.** Nothing here has a number, and the one check that would apply, links, is wrong on all 3,207 findings,
because the site resolves `/functions/x/` and `[term](g)` by rules `tessr` does not know. Yet the same check holds one
thing this project needed: it finds a merge conflict that stood on a published page for 26 days.

Tried at `b62aed24`, build `3a7544fe983f`. Run, unless marked *(inferred)*.

## What `init` said

```
79 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; ...
```

4.2 s. True, and Enter everywhere writes nothing: the right end. But the `next:` tells the owner of a folder of
documents to declare it. Doing so for the glossary (`--prefix GLO --plan`) drafts `{PREFIX}-{n}.md`, `174 not numbered`,
`2880 findings in 609 files, in 68 folders`, and drops the page of the term "template", since `template.md` is a reserved
name. Nothing on the way says that the tool is not for this project.

## Why no honest configuration exists

| Question | Does the guide answer? | Settled |
|---|---|---|
| Is any folder a registry? | UG-1: "a numbered collection of documents" | None. Pages are known by their path |
| Can I use only the link check? | No | Not without a registry (seen on `ruff`); an empty `docs/adr` was declared |
| Where does `/functions/x/` start? | UGD-7.1.3.1: at the repository root. No key says otherwise | `links.untracked` with each top section of `content/en`, a use the guide does not describe |
| `[term](g)`? | No | `links.untracked = ["**/g"]` |
| Anchors of definition terms and includes? | UGD-7.1.3.1 lists what is an anchor; these are not | 82 files in `citations.debt` |

Quiet on day one, it checks almost nothing: 2,993 links unjudged, 214 in debt.

## Findings: 3,207, all false

| Cause | Count | Example |
|---|---|---|
| a path from the site's root | 1,944 | `/functions/time/format/` |
| a glossary link | 1,049 | `[time zone](g)` |
| the anchor of a definition-list term | about 145 | `` `Bar` `` then `: (string) ...`, cited as `#bar` |
| an anchor that comes from an included fragment, or lies in the page that includes it | about 31 | `#background-color` |
| a shortcode as the destination | 36 | `{{% eturl rss %}}` |
| others | 2 | a page path; a heading with an explicit `{#id}` |

**The rule and its proof.** `layouts/_markup/render-link.html` and `hugo.toml` give the site's rule: a path is a page of
`content/en`, then a resource; `g` looks up the glossary page of the link's text; `autoDefinitionTermID = true` gives every
definition term an id; `include` inserts a page of `_common`. My script applies it: 3,200 findings resolve, page and
fragment. I read the other 7, which my script misreads: each target exists. Hugo itself was not run.

## Citations

| Form | Occurrences | Read |
|---|---|---|
| `[text]: /functions/x/`, the form the style guide asks for | 1,799 | 0 |
| `](/functions/x/)` inline | 118 | 0 |
| `[term](g)` | 1,056 | 0 |
| `](#fragment)`, same page | 2,437 | 177, each one refused wrongly; the others pass unlisted |
| `include` and `glossary-term` shortcodes | 340 | 0 |

By distinct place: 177 of 5,425, none as a citation of a document.

## Replay
The first 150 of 176 commits: 121 pass, 8 refused, 21 refused for older findings only; the last 26 were not replayed.

- **All 8 refusals are wrong.** 6 bring 20 findings on links that are right at that commit (19 by the script, 1 by
  reading). 2 are `E-DEBT-STALE`: the author had removed the last false finding of a listed file, and had to edit
  `.tessera/registries.toml` for it.
- **Caught, and true:** `E-CHECK-CONFLICT` in `content/en/functions/images/QR.md`, lines 32 to 36, present when the window
  opens. `<<<<<<< HEAD` came in on 2026-11-17 (`e302e964`, "Apply style guide to images functions"), and the project
  removed it on 2026-12-13 (`51b2600a`, "Remove conflict markers from images.QR page"). The commit is older than the
  window; that the hook would have refused it is *(inferred)*, since the check of the tree does.
- **Unseen:** none proved. Two commits named "Fix link" (`35099251`, `d3900fd5`) changed links whose old target existed.
- 36 more findings joined the debt in silence; all are false too.

By hand on the tip:

| Act | Result |
|---|---|
| a new page written in the house way, with a definition term it links | refused, `E-LINK-ANCHOR`: wrong |
| rename `GetRemote.md`, which 10 files name | refused for the debt list and for `#key`, both beside the point; the 10 links are not mentioned |
| delete it | refused only because the debt list names it; for a page not in that list, nothing *(inferred)* |
| `tessr mint adr "New page"` | `docs/adr/ADR-1.md`: no use here |

## Needs

| Need | Count |
|---|---|
| `no-fit` | the whole project; nothing says so |
| `named` | 1,029 pages known by path, 174 glossary files by term |
| `false-alarm` | 3,207 findings; 8 of 150 commits |
| `other:site-root` | 1,944 links that start at the site's root, `content/en`; a key for it would remove 61 % of the findings and let real breaks be seen |
| `citation-form` | 2,973 site paths and glossary links |

## What would make its maintainers refuse

Their build already warns on every link and fragment, by the right rule (`errorLevel = 'warning'`). The first `tessr
check` would print 3,207 errors, and quieting it takes 18 sections and 82 files listed by hand.

## Not covered

The last 26 commits; a build of the site; the generated `content/en/commands` pages apart from their links.
