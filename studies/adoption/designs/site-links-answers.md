# Answers to the review of `site-links`

Every point is settled: 21 as the review asks, R8 in another way. Nothing was refused outright. The criteria go from 8
to 11. Sections are those of `site-links-contract.md`; "design" is `site-links.md`. No prototype was run for these
repairs.

| # | Answer | Where |
|---|---|---|
| B1 | Dropped. `check` judges a site address and no reader follows it, so `RUL-200` points 3 and 5 stand; only point 1 changes | 2.2, C11, design 8 |
| B2 | One commit passes: a change of `links.sites` and `citations.debt` alone is judged by its own two lists, as an outcome-only change is. It works both ways, so a site can be given up. The `held:` line names the two steps, which also work before the first landing | 2.1, 2.5, C9 |
| B3 | `registry move` writes neither the key nor a list. No `next:` names the list, since `ADR-26`, section 2.25.7, says that none offers debt | 2.4, C7 |
| B4 | Under `--changed`, a link is judged when a changed path is any name its site address tries, the lower-case ones too | 2.2, C10 |
| R1 | A folder under another is refused, `E-CONFIG-SEMANTIC` | 2.1, C4 |
| R2 | An empty path is the file itself | 2.2, C3 |
| R3 | The grammar is stated, with spaces; `{ #caps }` is in the fixture | 2.2, C3 |
| R4 | The doors are the answer `links`, `tessr init --links` and a declaration; the place is after `debt:`, before `next:`. `sites` is valid beside `alone` | 2.1, 2.5, C4, C8 |
| R5 | `setup detect` prints the files and lists none. `RUL-168` stands | 2.4, C7 |
| R6 | Said in Consequences, with a criterion line | 4, C7 |
| R7 | The order is path, site address, then patterns, on the path alone. The `next:` names the page's file under the root | 2.2, C1 |
| R8 | **Settled otherwise.** The `next:` offers two ways, the anchor or a heading, so it does not name exactly one rewrite. The sentences of `ADR-8` and `UC-3` stay true and need no change | 2.3, C6 |
| R9 | The act prints one `stays:` line per link, to correct before the commit. A rewrite was not chosen: no trial has such a link. `ADR-8`'s promise on the move's commit is in the list to change | 2.2, C11, design 8 |
| R10 | An absent folder is valid; the order is add, move, remove | 2.1, C4 |
| R11 | The whole message is given | 2.2, C1 |
| R12 | The repository root is one, written `.`. The script now tries it: on the six projects that have such links, the folders and counts are the same | 2.5, C8 |
| R13 | The list is completed, and `AC-342` and `AC-345` are among those that change | design 8 |
| R14 | Both halves are said | 4, design 4 |
| R15 | Corrected. The search is `GetPage`; whether it ignores case was not run | design 4 |
| R16 | "Equal recorded answers" | C5 |
| R17 | "Site address" is defined at first use, and the arm is called the links arm. The labels stay until the mint | 2.2 |
| R18 | One sentence | 2.1 |

**Section 4 of the review**, the forms that pass and are dead: the relative link read one folder too deep, the page the
generator does not make and `.md` on a site of `.html` are now in Consequences and in the design, section 4.

**`first-minute`.** The root is named by the `held:` line and never asked. A plain no judges no link, so it names
none. Its offer of `links` says that a link that starts with `/` is judged as a path of the repository: once this key
lands, that sentence needs `or of the folder links.sites names`. That text is `first-minute`'s to change, with its
criterion on the two ways.

**Two costs of these answers.** The site change is a second exception to "a branch never grants itself leniency": for
the owner to see, though it has the bounds of the first. A site folder renamed to a folder inside itself cannot follow
the three commits, since neither may hold the other. It takes one site change that lists the files as debt.
