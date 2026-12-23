# Trial: Kubernetes enhancement proposals (`k8s-keps`)

**Verdict.** Poor fit: one numbering lies over 23 SIG folders and a Registry holds one folder, so 139 of 683 numbered
KEPs can be adopted under `KEP`, and `tessr` then calls the ids of the other 544 "never allocated". Its link check is
the useful part: 128 of 145 link findings are real defects.

Commit `4bc1288ebf`, 2,308 files. Everything below was run unless marked *inferred*.

## What init said (5 s; `--plan` took 31 s)

```
keps/sig-release: 5 numbered documents. Declare it, exclude it, or judge it as it stands? [judge] <Enter>
nothing declared
next: to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>
```

The five files are dated ones (`20190121-artifact-management.md` and four more). Of the 683 folders named by a number,
it says nothing. Enter everywhere leaves nothing: harmless, and a newcomer learns that the tool did not see the KEPs.

## The decisions
| Question | Does the guide answer? | How I settled it |
|---|---|---|
| One numbering, 23 folders | No | `setup declare keps` numbers 0 documents and drafts 510 files of debt; `keps/sig-node`, the largest, numbers 139 |
| `KEP` for each folder? | Yes, refused (UG-15.3) | 22 registries with 22 prefixes validate and number 646, but nobody writes those ids; the other 37 lie a level deeper |
| The template | Yes | `{n}-{title}/README.md`, proposed rightly by `setup declare` |
| 405 folders with findings | Yes, debt (UG-2.2) | The terminal asks once per folder; `--debt keps` is refused. I copied the plan's draft by hand |
| A KEP takes its issue's number | No | Create by hand, then `tessr adopt` |

`config/registries.toml` is that draft. It leaves out 544 KEPs: the nearest configuration, not
an honest one, since it declares that `KEP` means one SIG.

## Findings: 1,057 (1,022 as debt, 35 hidden by `check_links = false`)

| Class | Count | What |
|---|---|---|
| false | 904 | 843 name a KEP that exists in another SIG folder (387 are a document's own title); 47 an open proposal with no document yet; 10 a KEP of `jobset`, `lws`, `descheduler` or `spark-operator`; 4 placeholders |
| true | 135 | 61 missing paths, 67 missing anchors, 3 titles with a wrong number, 4 numbers of the scheme before issue numbers |
| undecided | 11 | 9 anchors that differ in letter case only, 1 heading with a trailing space in code, `KEP-3876` |
| noise | 7 | `TODO` or `tdb` left as a target, one line of prose read as a link definition |

Rules, each computed: an id is false when a folder of that number exists in the tree; a target is true when the path is
absent; an anchor is true when a second slugger, written for this trial, finds no such heading. Every id absent from
the tree (69) was read by hand.

Good: `2232-suspend-jobs` is titled `KEP-2322`; `5325-hpa-pod-selection-accuracy` is titled `KEP-5625`; in
`3107-csi-nodeexpandsecret` a badly indented fence turns the rest of the document into code, seen through seven anchors.

Missed: `keps/sig-node/2053-downward-api-hugepages` is titled `# KEP-1967: ...`. `KEP-1967` is another sig-node KEP, so
the title is read as a citation of it, and nothing is said.

## Citations
| Form | Occurrences | Read |
|---|---|---|
| `KEP-n` | 1,149 | 1,133 (841 of them refused) |
| URL of the KEP's folder on GitHub | 612 | 5 |
| `/keps/sig-x/n-slug`, mostly in `kep.yaml` | 469 | 45 |
| `enhancements/issues/n` | 233 | 0 |
| `kep.k8s.io/n` | 68 | 0 |
| `KEP n` | 60 | 2 |
| relative link | 39 | 23 |
| `KEP#n`, `KEPn`, `enhancements#n` | 29 | 3 |

As distinct places: 1,159 of 2,323 read, 298 read and accepted. `kep-number:` (1,193 metadata lines) is counted apart.

## Replay: 14 commits, 14 pass, 0 refused

Weak evidence: one commit touched a registered document; the rest is debt, which blocks nothing. Three debt items were
added: two correct citations, one link already broken. Nothing caught. Not seen: `a08f18b475` renumbered
`0000-community-forum` to `6534`, outside the Registry.

By hand on the tip:

| Act | Result |
|---|---|
| `tessr mint sig-node "Pod widget lifecycle"` | `KEP-6387`, `6387-pod-widget-lifecycle/README.md`, one line `# KEP-6387 — Pod widget lifecycle`. Wrong number (no issue gave it), wrong separator, no template, no `kep.yaml` |
| commit `keps/sig-network/6387-other-thing/` next | accepted in silence: one number, two KEPs |
| commit `keps/sig-node/6700-...` by hand | refused `E-ENTRY-UNREGISTERED`, though the file is as the project wants it; `tessr adopt` gives `KEP-6700` |
| move a KEP to `sig-auth` | refused `E-ENTRY-UNBOUND`: wrong. The project did this to `4815` |
| rename a KEP's folder; delete a cited KEP | followed; refused, right |

## Needs
| Code | Count | Note |
|---|---|---|
| `several-folders` | 544 documents kept out, 843 false findings | the one that decides |
| `outside-number` | every new KEP | the next mints reach `6395`, `6404`, `6406`, held elsewhere (*inferred* from the counter) |
| `citation-form` | 1,164 places unread | URLs first, then `kep.yaml` paths |
| `false-alarm` | 904, or 61 with one Registry over all folders (*inferred*) | |
| `house-form` | every mint | template of 830 lines and a yaml file |
| `fork-contributor`, `first-minutes` | 14 of 14 commits; 683 documents unseen | |
| `existing-duplicate` | `2133` in two SIGs, `0000` three times | blocks only once folders are joined |
| `named`, `other:title-number` | 7 dated KEPs; 4 wrong titles, 3 seen | |

## What would make its maintainers refuse

A first screen that names five dated files; then 405 questions; then "KEP-1027 was never allocated" on the first line
of `KEP-1027`. A number service that ignores the issue tracker offers them nothing they lack.

## Not covered
GitHub's treatment of letter case in anchors; whether each issue cited exists; the minutes a person needs.
First check 43 s, warm 1.6 s, engine 459 MB, on a loaded machine (load 12 on 4 cores).
