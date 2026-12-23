# WHO SMART Immunizations: trial of `tessr`

**Verdict.** No fit: the 505 numbered objects are FSH files generated from WHO spreadsheets and named by process and
antigen, and `tessr` reads neither the files nor any of the 13,198 ids counted. `init` looked past them and offered
to number 82 pages that a script had cut out of PDF files.

Tried at `31220c5a788f`, build `3a7544fe983f`, schema 15. Everything below was run, unless marked inferred.

## What init said
`tessr init`, Enter at each of its six questions (6.7 s with a warm engine; the plan before it took 25 s). Four of them:

```
library/9789275119532-eng/sections: 17 numbered documents (SEC). Declare it, exclude it, or judge it as it stands? [judge]
library/facilityanalysisguide-immunization/sections: 56 numbered documents (SEC). …
library/immunization-summary-table-2/sections: 2 numbered documents (SEC). …
library/monitoring-metrics-…/sections: 7 numbered documents (PAGE). …
nothing declared
next: to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>
```

Enter leaves nothing, which is right. The offer is wrong: `sec-006-1-about-the-data.md` is the seventh piece of a PDF,
with `source_pdf` and `source_sha256` in its front matter. A maintainer who answers "declare" gets permanent ids for
positions that the next extraction may move (inferred). Nothing is said of the FSH files.
`tessr init --plan` ends with `would write .tessera/registries.toml:` and a draft whose registries are all comments; the
terminal, given the same default answers, writes no file.

## Decisions on the way

| Question | Does the guide answer? | Settled |
|---|---|---|
| Are the four folders `init` found ours to number? | Partly (UG 2.1 says how to declare, not when to leave alone) | No |
| Can the `.fsh` files be declared? | Partly (UG 15.4, `.md` only) | No |
| 87 links to pages that the build writes | Yes, if one looks: `links.untracked` in UG 15.3, explained in UGD 7.1 | See below |

No honest configuration exists. `config/registries.toml` declares an empty `docs/adr`, with the debt that `setup declare`
drafts, so that every finding shows; the harness ran with it. `config/registries.with-link-keys.toml` is the better one
for a maintainer who wants the link check: with `links.untracked` and one file in `citations.history`, `tessr check` gives
`0 findings` and counts `41 links in 10 files`. `init` and `setup declare` propose debt instead, and do not name that key.

## Findings
87, **all false**. Each was computed from the tree:

| Count | Cause | Proof |
|---|---|---|
| 44 | `personas.html`, for `input/pagecontent/personas.md` | The page exists and `sushi-config.yaml` lists it; each anchor is a heading of that page, or an `id` in the annex appended to it |
| 33 | An anchor in `annexes/processes-swimlanes.md` that is not in that file | `annexes.json` appends the file to `business-processes.md`, whose headings give these anchors under kramdown's rule |
| 7 | `package.tgz`, `definitions.*.zip`, `examples.*.zip` | Written by the FHIR IG Publisher; inferred, the publisher is not in the tree |
| 3 | `artifacts.html` | Named in `sushi-config.yaml` as a generated page |

One true finding existed at the start of the window: `[issues](issues)` in `README.md`. The project repaired it
in `29080423`, on 2026-10-15.

## Citations

| Form | Occurrences | Read |
|---|---|---|
| Decision table, `IMMZ.D2.DT.BCG` | 3,649 | 0 |
| Id run together in a file or library name, `IMMZD2DTBCG…` | 3,754 | 0 |
| Business process, `IMMZ.D`, no number | 1,891 | 0 |
| Data element, `IMMZ.D.DE10` and `IMMZ.D.DE.10` | 1,134 | 0 |
| Process step, `IMMZ.D2` | 941 | 0 |
| Schedule, `IMMZ.D18.S.Hib` | 897 | 0 |
| Indicator, `IMMZ.IND.01` | 797 | 0 |
| Functional requirement, `IMMZ.FXNREQ.001` | 135 | 0 |

Nearly all are in FSH, CQL and JSON. The counts include the lines that define an id, so they are an upper bound.
A prefix is up to 8 capitals or digits before a dash and a number, so no part of this scheme can be declared.

## Replay
21 commits, 21 passed. None was refused, and none could have been: no commit adds or renames a markdown document. The
window holds 196 renames of FSH, CQL and test files. No old name is still written in `input/fsh`, `input/cql`,
`input/tests`, `input/maps` or `input/pagecontent`, so nothing broke there, and `tessr` would not have known. When the
configuration landed on the older start of the window, two debt lines named files not yet written: `E-DEBT-STALE` twice.

By hand: `tessr mint adr "First decision"` gives `ADR-1`, which is nothing of the project's. A rename or a deletion of a
project document was not tried, since none can be registered.

## Needs
- `no-fit`: 505 documents. The tool should say so, and not offer the extracted pages in their place.
- `other-format`: `.fsh`, `.cql`, `.xlsx`; 13,198 ids unread.
- `named`: `IMMZ.D18.S.Hib` is a process, a step and an antigen; 18 is shared by every schedule.
- `outside-number`: ids come from WHO spreadsheets, and `tools/node/processDAK.js` writes the files.
- `false-alarm`: 87 of 87, all links into the rendered site.
- `first-minutes`: four questions about the wrong folders.

## What would make its maintainers refuse
The first report they would see is 87 broken links that all work on the site, and not a word about the ids they manage.

## Not covered
The published site; the `.xlsx` files, which were not opened; ids inside `library/`. First check 18.5 s, then 1.6 s,
engine 313 MB, on a loaded machine.
