# Trial: `future-standards` (future-architect/coding-standards, commit `37acc79`)

**Verdict: poor fit.** Nine long guides known by their names gain nothing from numbers, and `tessr` never says so. Its
link check is accurate on Japanese anchors by GitHub's rule and would have helped, but it cannot be used without
declaring a registry.

## What init said
`tessr init`, Enter at every question, 1.8 s:

```
4 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... init recognises none of your folders of documents, and creates docs/adr beside them only on a yes
  next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; ...
```

True, and Enter leaves nothing behind, which is right here. It is not useful to a stranger: it does not say that these
documents may not be what `tessr` manages, and its `next:` leads straight to numbering them.

## Decisions on the way to a configuration
| Question | Does the guide answer? | Settled |
|---|---|---|
| Is anything here a registry? | No chapter says when not to adopt | Declared `documents/`, the nearest thing |
| Can the link check run alone? | No | Tried: `E-CONFIG-SCHEMA ... missing required key registries` |
| One registry or four? | UG-15.4 (any depth) | One |
| Prefix | UG-2.1 (the owner names it) | `STD`, invented |
| Numbers for files that state none | UG-2.1 | `tessr adopt documents`: 9 adopted, no file changed |

The configuration in `config/` leaves out the four `index.md`. The nine numbers exist only in the ledger: no document,
menu or link shows them. No honest reason to have them was found.

## Findings
At the tip: **0**, nothing hidden. This is a real result: 17 anchor links, 12 of them Japanese or mixed, and 14 file
and folder links all resolve. Four `#stream-api-2` links look broken, and `tessr` rightly sees the `<a id="stream-api-2">`.

GitHub's rule is not the site's. VitePress 1.6.4 (source read; the project locks 1.6.3) makes heading ids with NFKD and
keeps `・`, and does not rewrite the link. By that rule, not checked on a build:
- 5 links pass `tessr` and lead nowhere on the site: `Javaコーディング規約.md:1029` and `:1708`, and one
  `#ラムダ式メソッド参照コンストラクタ参照-1` in each of the `for_8`, `for_11` and `for_17` editions;
- at the start of the window, `git_branch_standards.md:444` was refused (`E-LINK-ANCHOR`) and works on the site: its
  link has a decomposed `ブ`, as the site's ids do. A false alarm there, a true one on GitHub.

## Citations
| Form | Occurrences | Read |
|---|---|---|
| Relative link to a document | 10 | 10 |
| Link to a heading of the same document | 17 | 17 |
| Link to a folder | 4 | 0 as a citation (its target is checked) |
| URL of the published page | 7 | 0 |
| GitHub URL of a file (9 of source or folders, 10 of built files on `gh-pages`) | 19 | 0 |
| Site path in `.vitepress/config.mjs`, `/documents/….html` | 26 | 0 |

27 of 83 read. The 26 site paths are the menu, and a rename breaks them unseen.

## Replay
6 commits: 1 passed, 1 refused, 4 refused only for the two findings already there (debt would let them pass).
- `da43334` moved the Git guide to another repository. Refused **rightly**, twice: `README.md:30` still linked the
  deleted folder (the project removed that line in `1b780b1`, seven months later), and `STD-2` had lost its file.
- One of the two older findings, `OpenAPI_Specification_3.0.3.md:733`, linked a heading that did not exist. The project
  removed the link in `a2b6a5d`, seven months later. The other is the decomposed link above.

By hand on the tip:

| Act | Result |
|---|---|
| `tessr mint documents "Pythonコーディング規約"` | `documents/STD-10.md`, `# STD-10 — Pythonコーディング規約`. The project wants `documents/forPython/<name>.md`, front matter and `<page-title/>` |
| The file as the project makes it | `E-ENTRY-UNREGISTERED`, then `tessr adopt` |
| Rename a linked guide | Refused rightly: `forJava/index.md:27`. The dead menu path in `config.mjs` is not mentioned |
| Delete it | `E-ENTRY-UNBOUND` and `E-LINK-TARGET`, both right |
| Reword a linked heading | `E-LINK-ANCHOR`, right |

**Section addresses are worthless in Japanese.** The slug keeps no Japanese letter: 313 of 507 sections are
`section` or `section-<n>`, such as `STD-1.section-4.section`. A new chapter shifts those after it (`tessr check` sees
it: `E-CITE-STALE`, fixable). With a title in the template, `tessr mint documents "命名規約"` offers
`documents/section-11.md`.

## Needs
| Need | Count |
|---|---|
| `named` | 9 of 9 documents |
| `no-fit` | the whole set; `init` does not say so |
| `house-form` | every mint: folder, name, front matter, first line |
| `citation-form` | 52 unread (26 site paths, 7 site URLs, 19 GitHub URLs) |
| `other:section-slug` | 313 of 507 sections |
| `other:site-anchor` | 6 links judged against the site's rule |

## What would make its maintainers refuse
Numbers nobody asked for. They already run ESLint with a link plugin, added in the commit that repaired the README.

## Verified and inferred
Verified by running: every output, count and commit above. Inferred: how the site behaves, from VitePress's source.

## Not covered
The site was not built. The `.docx` and `.html` editions, and links to other sites. Time to a configuration was not measured.
First check 8.3 s on a loaded machine, warm 0.8 s, engine 163 MB.
