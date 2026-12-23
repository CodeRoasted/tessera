# Trial: Go proposals (`go-proposals`)

**Verdict.** Poor fit, though the files themselves fit: 89 of 91 numbered designs adopt as they stand, and links between
them are followed. But a design's number is its GitHub issue, so every mint is wrong, and nobody writes an id `tessr`
reads: 7 of the 53 places that name a design here are seen.

Commit `83ee2aaf9f`, 301 files. Everything below was run unless marked *inferred*.

## What init said (16 s; `--plan` 19 s)

```
design: 122 files. Declare it as a registry? [Y/n]
  key [design-notes]   prefix [DN]   title [Design notes]
design: 2 files state DN-25530. Which one is the record? [neither]
...
  87 numbered, DN-2775 to DN-76331
  35 not numbered (unregistered until adopted): design/15292/2010-06-type-functions.md …
```

The folder, the template `{n}-{title}.md` and both duplicates are right. `DN` means nothing to a Go reader. The first
line is clear to someone who never saw the tool; "unregistered until adopted" is not.

**Enter at every question leaves a bad state.** The second `init` ends with `next: tessr adopt design --plan`, which would
give `DN-76332` to `DN-76366` to 35 drafts and annexes, `design/TEMPLATE.md` among them, all numbers future issues will
bear. Until then a commit that touches `design/go2draft.md` is refused. The cure, `candidates = "named"`, is printed one
line above, as a condition.

## The decisions

| Question | Does the guide answer? | How I settled it |
|---|---|---|
| Which prefix, when the project writes none? | No | `PROPOSAL`, the word its prose uses |
| 35 files with no number | Yes, UG-15.4 | `candidates = "named"` |
| Two files for `25530`, two for `55022` | Yes, asked by `init` | `--record`: `25530-sumdb`, `55022-pgo` |
| Judge links? | Yes, UG-15.3 | On. The draft had turned them off; they are the only citation read |
| A design takes its issue's number | No | Write the file, then `tessr adopt` |

The question on `55022` is a real catch: `55022-pgo-implementation.md` says "Discussion at https://golang.org/issue/55025",
so its file name bears the number of another issue.

## Findings: 53
| Class | Count | What |
|---|---|---|
| false | 18 | `design/44167/gc-pacer-redesign.src.md`: a source whose generated twin stands one folder up. Computed: all 18 pictures exist at the path seen from there |
| false | 17 | anchors such as `#Type-inference` and `#appendix_page-traces` |
| true | 16 | 9 addresses with no scheme (`golang.org/cl/33671`, `gri@golang.org`), 2 missing pictures, 5 anchors with no heading |
| noise | 2 | `XXX` left as a target |

The 17 anchors follow the form Gitiles gives a heading: letter case kept or lowered, spaces to `-`, other signs to `_`.
Computed: under that rule all 17 name a heading that exists, and the 5 true ones do not. That the published pages
(`go.googlesource.com`) use the rule is *inferred*, from memory and three documents that write it.

## Citations
| Form | Occurrences | Read |
|---|---|---|
| relative link to the file | 7 | 7 (three wrap a line, which the harness counts as unread) |
| `golang.org/design/n-name` | 10 | 0 |
| absolute URL of the file | 11 | 0 |
| `golang.org/issue/n`, `go.dev/issue/n` | 188 | 0 |
| `github.com/golang/go/issues/n`, `golang/go#n` | 67 | 0 |
| `#n` | 205 | 0 |
| `issue n`; `proposal #n` | 27; 9 | 0 |
| `PROPOSAL-n` | 0 | 0 |

Most issue numbers name no design here. 53 distinct places do; 7 are read. By hand, a text citing
`https://golang.org/design/99999-nothing` was accepted.

## Replay: 7 commits, 5 pass, 2 refused, both wrongly
`0ecc9c77fa` adds `68578-mutex-spinbit.md` and `ccb094a980` adds `70257-memory-regions.md`, each named as the README asks.
Both are refused `E-ENTRY-UNREGISTERED`; `tessr adopt` clears both, at the right number. I count them wrong because the
file had no defect: the step serves the Ledger, not the author. Nothing else broke.

By hand on the tip:

| Act | Result |
|---|---|
| `tessr mint proposals "Faster maps"` | `design/76332-faster-maps.md`, the right form of name, a wrong number, and `# PROPOSAL-76332 — Faster maps` where the project writes `# Proposal: Faster maps` |
| add `77001-by-hand.md`, `75000-lower.md`; a second file for `74609` | adopted at their numbers; refused, right |
| rename or delete `17503`, which `26903` links | refused with both links, right; the rename is **silent under the `check_links = false` that `init` drafts** |

## Needs
| Code | Count | Note |
|---|---|---|
| `outside-number` | every new design | decides the case |
| `citation-form` | 46 of 53 places unread | URLs, then `#n` |
| `fork-contributor` | both new designs | Gerrit authors cannot push a Ledger (*inferred*) |
| `false-alarm` | 35 of 53 | |
| `other:renderer` | 17 of those 35 | no key names a renderer |
| `first-minutes` | 35 files offered a number | |
| `house-form` | 77 of 91 titles open with "Proposal:" | |
| `existing-duplicate` | 2 numbers, 4 files | settled by one question each |
| `named` | 24 files with a name only | left out, their 29 links still judged |

## What would make its maintainers refuse
They have a number service, the issue tracker, and it is the one readers follow. What is left is a link checker that
doubts correct anchors, and a refusal on each new design.

## Not covered
Gerrit was not simulated. First check 10 s, warm 0.75 s, engine 192 MB, on a loaded machine (load 12 on 4 cores).
