# Trial: `ss14-docs` (space-wizards/docs, commit `dc770d4`)

**Verdict: poor fit.** The design proposals are known by name and spread over 11 folders, so the numbers `tessr` gives
them would live in the ledger alone. Its link check is good here: it refused two commits in the window, both rightly.

## What init said
Enter at every question, 3.9 s:

```
62 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... found 62 folders of documents, none numbered or recognised.
  next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; ...
```

True, and nothing is written. It does not mention the 11 folders named `proposals`, the one set
a maintainer would think of. Enter gives nothing: right for the numbers, and no link check either.

## Decisions on the way to a configuration
| Question | Does the guide answer? | Settled |
|---|---|---|
| Which folder? 11 are named `proposals` | No: one registry, one path | The parent, `src/en/space-station-14` |
| How to keep only files under a `proposals`? | No: `exclude` has no negation | `**/[!p]*/*.md` (a folder not beginning with `p`), then 13 paths |
| Debt or fix for 9 findings | UG-2.2 | Debt, 5 files |
| Links to built pages | Only UGD-7.1 (`links.untracked`) | Left as debt, so that they are counted |
| Numbers for files that state none | UG-2.1 | `tessr adopt src/en/space-station-14`: 36 adopted |

The result is honest but fragile: any new page outside a `proposals` folder at the top of the tree is asked for a number
(tried: `E-ENTRY-UNREGISTERED` for `newtop.md`). Left out: `general-proposals/robusthub.md`, and the other 295 pages.

## Findings: 9, of which 4 true and 5 false
| Code | Class | Count | Why |
|---|---|---|---|
| `E-LINK-ANCHOR` | true | 4 | `#Troubleshooting`, `#dataRecords`, `#Client`, `#Xenoborg-modules`: the heading exists, its id is in lower case, and a browser compares exactly |
| `E-LINK-TARGET` | false | 5 | `adding-new-maintainers.md:58,63,64,64,65` link `/en/….html`, pages of the site, which is served at its root. All five sources exist and are in `SUMMARY.md` |

Each target was resolved by a script with mdBook's rules. The 6 dead links inside HTML comments are rightly not reported.

## Citations
"Read" means tied to a registered document or refused. Links between pages outside the registry are checked and not counted
as read.

| Form | Occurrences | Read | Checked as links |
|---|---|---|---|
| `src/SUMMARY.md`, `](en/….md)` | 332 | 36 | yes |
| Relative link to a page | 133 | 2 | yes, but in comments and `admonish` blocks |
| Redirect in `book.toml` | 70 | 0 | no |
| `https://docs.spacestation14.com/…` or `.io` | 42 | 0 | no |
| Link to a heading of the same page | 29 | 3 | yes |
| `github.com/space-wizards/docs/pull/<n>` | 29 | 0 | no |
| Site path `/en/….html` | 5 | 5 | yes, wrongly |
| GitHub URL of a file | 2 | 0 | no |
| `/src/en/….md` | 1 | 0 | no: in an `admonish` block |

46 of 643 read. 143 are neither read nor checked.

## Replay
30 commits: 22 passed, 2 refused, 6 refused only for one of the two findings already there. **Both refusals right:**
- `4b27f2d` deleted `staff-conflict-resolution.md`, still linked by `moderation-policy.md:5`. The next commit repaired it.
- `78ca292` added `planet.md` with 7 image paths written with backslashes. `a5a5bc1`, "Fix image paths", repaired them.

The two older findings were real as well; the project repaired them in `e249742` and `4b27f2d`.

**Not seen**, all there before the window:
- 3 links of `atmos-rework.md` (76, 78, 80) to anchors of `core-design.html` that are gone;
- 3 redirects of `book.toml` to no page, two misspelt (`spcae-station-14`, `general-developmnet`);
- `feature-proposals.md:46`, a `/src/…md` path inside an `admonish` block, which renders as prose and which `tessr` reads as code;
- 9 links of old meeting notes to a retired part of the site.

By hand on the tip:

| Act | Result |
|---|---|
| `tessr mint proposals "Clown car rework"` | `src/en/space-station-14/PROP-38.md`, `# PROP-38 — Clown car rework`: wrong folder, name and first line. Accepted by the commit hook, though in no `SUMMARY.md` |
| Copy `templates/proposal.md` into a `proposals` folder | `E-ENTRY-UNREGISTERED`, and 2 true `E-LINK-TARGET`: the template's own links die in any copy |
| Rename `SecDog.md` | Refused rightly: `SUMMARY.md:274` |
| Delete `game-director.md` | `E-LINK-TARGET` and `E-ENTRY-UNBOUND`, right |
| Move a proposal out of `proposals/` to its section | `E-ENTRY-UNBOUND`: the number is lost with the folder |
| Rename a page that a redirect names | Accepted; the redirect dies unseen |

## Needs
| Need | Count |
|---|---|
| `named` | 36 of 36 |
| `several-folders` | 11 folders, 36 documents; blocks the mint |
| `house-form` | every mint; the project has a template |
| `citation-form` | 143 neither read nor checked |
| `false-alarm` | 5 of 9 |
| `fork-contributor` | 20 of 30 window commits land a pull request (that they come from forks is inferred) |
| `other:rendered-fence` | 358 `admonish` blocks, 8 links in them |

## What would make its maintainers refuse
A number per proposal that no page shows, 14 `exclude` items, and a check that rejects the links their site needs.

## Verified and inferred
Verified by running or by script: every count, output and commit. Inferred: rendering, from mdBook's rules, not a build.

## Not covered
No build of the site, no pull request from a fork, no Russian page checked. Time to a configuration was not measured.
Defect: `tessr adopt proposals`, the key as `mint` takes it, says that a path is missing.
First check 15.4 s, warm 0.6 s, engine 227 MB.
