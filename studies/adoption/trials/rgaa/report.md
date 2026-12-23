# RGAA, the French accessibility criteria: trial report

**Verdict: no fit.** A criterion is `theme.criterion` and a test `theme.criterion.test`, written as folder and file
names: no configuration holds them as one numbering, and the nearest one holds 14 criteria of 106. The link check, on by
default, gives 108 findings of which 106 are false.

Tried at `ca4019f9`, build `3a7544fe983f`. "Inferred" marks what was not run.

## What init said
> 249 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]

Enter ends in `E-INIT-EMPTY`; nothing is written (24 s for the harness step). Safe, but untrue to a reader: 106 folders
are named `1.1` to `13.12`, and 258 files `1.md`, `2.md`. The `next:` line, `tessr setup declare <folder>`, does not help:
over `src/rgaa/criteres` it drafts `{PREFIX}-{n}.md`, counts "364 not numbered", and proposes 56 findings as debt.

## Decisions on the way to the configuration

| Question | Does the guide answer? | Settled how |
|---|---|---|
| Can a number be `10.4`? | No text says it cannot; a template has one number field (UG-16.1) | It cannot |
| One registry for each theme, `10.{n}/index.md`? | Not in the guide | Valid for one theme. For 13: `E-CONFIG-SEMANTIC`, "storage paths overlap", even with `candidates = "named"` |
| A registry for each `tests` folder? | No | 106 registries; also refused beside a theme, whose folder contains it |
| The glossary, 119 files named by term? | UG-12 wants one table, not one file for each term | Left out |
| Are `/obligations/` and `#cadre` broken? | UG-15.3 names `check_links` for one registry; most of these files are in none | Left judged, to measure |

Tried: theme 10 alone, prefix `C10`, 14 criteria at their own numbers. It leaves out 92 criteria, 258 tests and 119
terms. An honest maintainer would stop here.

## Findings: 108, 2 true, 106 false

| Class | Count | Rule, proved by computation |
|---|---|---|
| false | 73 `E-LINK-ANCHOR` | `[cadre](#cadre)`: the layout `rgaa.njk` rewrites `#` to `/methode/glossaire/#`, whose anchors are the file names of `src/rgaa/glossaire`; that file exists |
| false | 33 `E-LINK-TARGET` | `/obligations/...`, `/doc/...`: Eleventy serves `src` as the root (`.eleventy.js`); `src` holds that page or file |
| true | 1 `E-LINK-ANCHOR` | `criteres/5.1/annexe.md:12` links `#table-descriptions-techniques`; no term has that name |
| true | 1 `E-LINK-TARGET` | `faq/quels-supports.md:12` links `obligations/champ-application/` without the leading `/`, from a page under `/rgaa/faq/` (the page's address is inferred from the site's rules, not built) |

Both true ones deserve a repair, and are lost among the false. Only 74 of the 931 glossary links of `src/rgaa` were
judged: the others are in front matter, which `tessr` does not read as links.

## Citations: 0 read of 174 in the sources

| Form | Example | Occurrences | Read |
|---|---|---|---|
| Criterion or test in prose | `critère 1.9`, `les tests 11.4.2 et 11.4.3` | 151 | 0 |
| Shortcode | `{% crit 12.2 %}` | 23 | 0 |

13 of them concern theme 10, the declared one. The generated `RGAA/*.json` repeats 136 more. By a script of mine, every
reference outside the revision notes names a criterion or test that exists. In the notes, `11.9.3`, `10.4.3`, `6.4` and
`12.15` name nothing today, and rightly: they quote old text.

## Replay: 43 commits, 36 pass, 7 refused, 7 wrongly
None of the 7 is for a finding the commit brought: the commit touches a page that already held a correct site link
(`kit-audit.md` in 5 commits, `nouveautes.md` in 1, an accent-free anchor of `notes-de-revision-4-1-1.md` in 1). Kept as
debt, as `init` and `setup declare` propose, they would not block. No document was added or renamed. Nothing was caught.

The project's own repair of this kind, "Référence à un test inexistant" (`11.9.3` to `11.9.2`, commit `1cdb923`), came
before the window. It was a dead reference for almost ten months, in a form `tessr` does not read.

By hand on the tip, with theme 10 declared:

| Act | Result | Right? |
|---|---|---|
| `tessr mint theme-10 "Contenu lisible"` | `src/rgaa/criteres/10.15/index.md`, one line `# C10-15 — Contenu lisible` | Number and path right. The content is wrong: the site and `scripts/generate-criteria.js` read a front matter `title` |
| New `10.16/index.md`, then `1.10/index.md` | the first refused until adopted, the second unseen | Half |
| Rename `10.4` to `10.17` | `E-ENTRY-NAME` | Right |
| Delete `10.8` | `E-ENTRY-UNBOUND` | Right |
| Delete `11.2`, which `11.9/annexe.md` cites | commit passes | Missed |
| Delete the glossary term `prise-de-focus`, linked from a criterion | commit passes | Missed |

## Needs

| Need | Count | Note |
|---|---|---|
| `several-folders` | 92 criteria out, then 258 tests | a number made of two or three parts of the path |
| `citation-form` | 174 unread | dotted, in French, and shortcodes |
| `false-alarm` | 106 | two rules of the site |
| `named` | 119 terms, 931 links | one file for each term, cited by its slug |
| `house-form` | every mint | front matter, no first line |
| `first-minutes` | 1 | numbered folders not seen |

## What would make its maintainers refuse
1. It cannot hold their numbering at all.
2. 98 % of what it reports on day one is a correct link.
3. The one check they need, "does test `11.9.3` exist?", is the one it does not make.

## Not covered
The site was not built. The drift between `RGAA/criteres.json` and its sources, and the `.odt` and `.pdf` editions.
