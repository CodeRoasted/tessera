# OWASP WSTG: trial report

**Verdict: poor.** All 135 test scenarios can be adopted at the numbers they state, in 13 registries, with no false
finding. But the ids become `INFO-2` where the project writes `WSTG-INFO-02`, which `tessr` never reads, and the project
renumbers chapters: when it did, the repair `tessr` printed tied a number to another test.

Tried at `4d61ab05`, build `3a7544fe983f`. "Inferred" marks what was not run.

## What init said
It asked one question for each of 15 folders, all true, such as:
> document/05-Information_Gathering: 9 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]

Enter at all of them ends in `nothing declared`: a harmless nothing. It did not say that each file holds its own id in a
table (`|WSTG-INFO-02|`), nor offer `INFO` as a prefix. It also asks about folders that hold no scenario:
`03-The_OWASP_Testing_Framework`, `18-Reporting`, and the template.

## Decisions on the way to the configuration

| Question | Does the guide answer? | Settled how |
|---|---|---|
| Can the prefix be `WSTG-INFO`? | Only in the depth guide: `^[A-Z][A-Z0-9]{0,7}$` | No. `INFO`, `CONF`, and so on |
| One registry or 13? | Yes: one folder each | 13, one for each category |
| `01.1-Oracle.md`, 13 files under a parent test | UG-15.4, and a printed hint | `candidates = "named"`; they have no number |
| `00-..._Overview.md`, 4 files | No. `setup validate` says `valid`, then `init` refuses `E-FORM-NAME` once the file has landed | Excluded by name; the message says how |

The last one costs a second landing on the Default branch. `setup declare`, folder by folder, excludes these files alone.

## Findings: 1, true
`.github/workflows/scripts/README.md:6` links `../../www/scripts/README.md`, which is gone. My own resolver finds the same
single broken link in 982. Their CI checks changed documents and never saw this one (inferred from its age).

## Citations

| Form | Example | Occurrences | Read |
|---|---|---|---|
| Relative link to a scenario's file | `](../11-Injection/16-Mass_Assignment.md)` | 717 | 717, as links |
| Id | `WSTG-INJT-16` | 333, of which 270 in the generated checklists | 45, only through the link around them |
| Versioned id | `WSTG-v42-INFO-02` | 7 | 0 |

`WSTG-INFO-77`, made up, passes; `INFO-77`, which nobody would write there, is refused. The 135 ids in the files' own
tables are left out. So are the 329 numbers of the tables of contents (`5.2 [Fingerprint Web Server](...)`), each beside a link.
By a script of mine, all 45 pairs of an id and a link agree at the tip; no `tessr` check would say if one did not.

## Replay: 141 commits, 117 pass, 24 refused

| Commits | Why | Right? |
|---|---|---|
| 4 new scenarios (`WASM-4` to `6`, `APIT-11`) | `E-ENTRY-UNREGISTERED`; the printed `tessr adopt` clears it at the right number | Right, by the tool's contract |
| 2 renames with an edit, same number (`1195f58`, `d9b7204`) | unbound and unregistered; the printed `relink` clears it | Right, by the same contract |
| 3 renumberings (`61b0d0e`, `77fb0d0`, `38b8d8d`) | a number changes its document | Wrong: the project means it, and the advice is worse, below |
| 15 last commits | 23 `E-MOVES-LINE`: relink lines nobody recorded with `tessr sync` | Undecided: an effect of the replay, where nobody runs `sync`; no commit was at fault |

**The advice that changes an id's meaning.** Replayed by hand, `38b8d8d` moves SQL Injection from 2 to 1 and HTTP Parameter
Pollution from 1 to 18. git reports both as renames, 97 % and 99 % alike. `tessr` prints:
```
E-ENTRY-UNREGISTERED: document/11-Injection/01-SQL_Injection.md ...
  next: tessr relink INJT-1 document/11-Injection/01-SQL_Injection.md
```
Done as told, `INJT-1`, until then "HTTP Parameter Pollution", is "SQL Injection", with no warning. The two large
renumberings brought 100 findings, and following the lines cleared nearly all of them this way.

Caught that the project repaired later: nothing. Broken and unseen: a script over all 141 commits finds no broken link and no
id at odds with its file name. The project keeps itself tidy. One omission was repaired by hand, `41de998`: two new
scenarios missing from the table of contents. `tessr` has no check for that.

By hand on the tip:

| Act | Result | Right? |
|---|---|---|
| Mint in `info` | `10-shadow-api-versions.md`, `# INFO-10 — ...` | Number right. The house wants `10-Shadow_API_Versions.md`, a plain title, and the id table |
| Mint in `apit` | `APIT-100` | Wrong: the next is 12. A placeholder was once named `99-GraphQL.md` |
| Mint in `injt` | `INJT-28` | Wrong: the next is 26. History once went to 27 |
| Rename `11-...` to `13-...` | `E-ENTRY-NAME` and 3 broken links | Right |
| Delete `16-Mass_Assignment.md` | 12 findings: the file, and 11 links to it | Right, and the best moment of the trial |

## Needs

| Need | Count | Note |
|---|---|---|
| `citation-form` | 295 unread | a prefix with a dash, and a version inside |
| `several-folders` | 13 registries for one id family | nothing kept out |
| `house-form` | every mint | name case, title, id table |
| `other:renumbering` | 3 commits, 100 findings of 144 in the two largest | ids "may change between versions" (README.md) |
| `first-minutes` | 15 questions, Enter declares nothing | |
| `fork-contributor` | all contributors | CONTRIBUTING.md: "fork the project"; a new scenario needs `adopt` (not run) |

## What would make its maintainers refuse
1. The ids are not theirs, and theirs are not checked.
2. Before a release they renumber freely; a Ledger never forgets, so two mints of 13 are already wrong.
3. Broken links, the part that works, are already checked by their CI.

## Not covered
The website's own scripts, the release branches, the checklists' generation, and a contribution from a fork.
