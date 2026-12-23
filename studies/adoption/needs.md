# What keeps thirty projects from adopting `tessr`: one count

Source: the thirty `trials/<id>/report.md` and `result.json`, `inventory.md`, `defects.md`, `judge/`. Every total here is printed by `python3 -I harness/count_needs.py`. No trial was edited: each change of definition stands in a table of that script, with its reason. **V** means a command or a script showed it. **I** means inferred. No design is proposed.

## 1. The state of the thirty
| Fit, as the trials judged | Projects |
|---|---|
| good, 4 | cosmos-sdk, govuk-aws, moj-modplatform, swift-evolution |
| usable, 2 | jabref, slips |
| poor, 15 | asvs, comply-soc2, ember-rfcs, future-standards, gesetze, go-proposals, jenkins-jep, k8s-keps, mastg, ms-terminal, riscv-isa, rust-rfcs, ss14-docs, stylecop, wstg |
| none, 9 | hugo-docs, multicodec, nist-oscal, peps, prom-runbooks, rgaa, rhel9-cis, ruff, who-immz |

"Poor" and "none" were not used alike. peps is "none" and jenkins-jep "poor" for the same cause, the format. Read again:
**6 fit, 12 could change, 12 never will** (section 7).

What the six that fit share (V, read in all six):
- Markdown files, in one flat folder for each series, one number in each name, one shape of name.
- The project gives the number itself. In five of six it is the next integer. In slips it is not, and its mint is wrong.
- They cite by relative link or by `ADR-38`. At least 41 % of occurrences are read. Of the 12 that could change, only wstg passes 14 %, by its links.
- Two of them gave one number to two documents in the past: jabref 5 times, swift-evolution 6 times.

The gain is small where numbers never collide. The reports of govuk-aws and moj-modplatform say so.

## 2. Enter at every question (V)
| Outcome | Count | Projects |
|---|---|---|
| The right registry | 2 | govuk-aws, slips |
| Nothing, and nothing is right | 9 | comply-soc2, future-standards, hugo-docs, nist-oscal, prom-runbooks, rhel9-cis, ruff, ss14-docs, who-immz |
| Nothing, though numbered documents are there | 12 | asvs, cosmos-sdk, ember-rfcs, k8s-keps, mastg, moj-modplatform, ms-terminal, rgaa, rust-rfcs, stylecop, swift-evolution, wstg |
| A draft whose commit `init`'s own hook refuses | 1 | jabref |
| A useless empty `docs/adr` | 4 | jenkins-jep, multicodec, peps, riscv-isa |
| A bad state | 2 | gesetze (a treaty on dangerous goods as decision records), go-proposals (the next step numbers 35 drafts) |

- Enter is right in 11 of 30. In 9 of these 11, right means that nothing happened.
- Three of the four that fit "good" get nothing by Enter.
- `init` says "none numbered" or "No folder of documents" over numbered files in asvs, mastg, stylecop, rgaa, peps and jenkins-jep.
- In k8s-keps, ms-terminal and who-immz it offers the wrong folders and is silent on the right ones.

## 3. Findings
5,403 findings, with the configuration that each trial's harness ran. gesetze's 210 come from another configuration and stay apart.

| | true | false | noise | letter case only | undecided | total |
|---|---|---|---|---|---|---|
| All thirty | 352 | 4,668 | 206 | 174 | 3 | 5,403 |
| Without hugo-docs | 352 | 1,461 | 206 | 174 | 3 | 2,196 |

20 projects have a finding. 13 have a true one, 16 a false one. In ten there is none at all. mastg (38), govuk-aws (5) and wstg (1) have true ones only. hugo-docs, prom-runbooks, slips and who-immz have false ones only.

| Why it is false | All | Share | Without hugo-docs | Share | What would remove it | Exists today |
|---|---|---|---|---|---|---|
| Path from the site's root, `/functions/x/` | 1,983 | 42.5 % | 39 | 2.7 % | Knowing where the site's root is | `links.untracked` silences them, right and wrong alike |
| Number held in a folder the registry cannot hold | 843 | 18.1 % | 843 | 57.7 % | One numbering over several folders | Limit, stated as liftable |
| Link syntax of the site, `[term](g)`, `#term` | 1,158 | 24.8 % | 73 | 5.0 % | Knowing the site's rule | As above |
| Anchor made by another rule than GitHub's | 230 | 4.9 % | 53 | 3.6 % | Knowing the renderer; reading an explicit `{#id}` | None |
| Page the build writes, copies or renames | 194 | 4.2 % | 193 | 13.2 % | Knowing what the build makes | `links.untracked`; `init` offers debt instead |
| Placeholder or test data | 187 | 4.0 % | 187 | 12.8 % | Leaving out templates and fixtures | `citations.exclude`, line directive |
| Number with no document here, rightly | 61 | 1.3 % | 61 | 4.2 % | A state "held elsewhere, not here" | None; debt only |
| Right at another address than the file's own | 12 | 0.3 % | 12 | 0.8 % | One case at a time | Line directive |

Two projects make 88 % of the false ones: hugo-docs (3,207) and k8s-keps (904). The shares are theirs before they are general. Counted by project, the site's own rules (rows 1, 3, 4, 5 and 8) make false findings in 13 projects. The missing folders make them in one.

**Letter case.** 174 anchors in 8 projects differ from a real one by letter case only: rust-rfcs 80, ember-rfcs 44, go-proposals 13, ms-terminal 13, k8s-keps 9, swift-evolution 8, ss14-docs 4, cosmos-sdk 3. The trials had called them true, false or undecided. I recomputed them from the pinned clones (V: 171 by script, 3 by reading). Whether a reader lands there is not decided: a browser compares exactly, and GitHub's script was never run. The 284 anchors of hugo-docs, rgaa and who-immz were not sorted by case.

**The judge** saw 360 findings blind. 319 agree. 36 differ by letter case alone, and there the judge's two halves contradict each other: one says `true`, the other `noise`. Five differ for another reason.
- Followed: 273 rust-rfcs and 57 go-proposals, where the heading states its id, `{#fixes}`. The same holds for 7 findings, not 2: true becomes false.
- Followed: 176 nist-oscal, a folder the build writes. Noise becomes false, as 91 like it in ruff.
- Not followed: 250 rhel9-cis, "not at the tip". The finding is of a replayed commit, and the project repaired it.
- Not followed: 72 go-proposals, a link to `XXX`. The same thing is noise in k8s-keps, which the judge did not see.

## 4. Citations
Occurrences, not places: one place can count under two forms. "Read" includes an id read only through the link around it.

| Form | Projects | Occurrences | Read | Mostly |
|---|---|---|---|---|
| Dash, `RFC-1` | 10 | 3,011 | 2,700 | 841 of the read ones are refused wrongly (k8s-keps) |
| Relative link to the file | 18 | 2,870 | 1,582 | most unread ones are between files of no registry |
| Space, `RFC 1` | 10 | 1,583 | 134 | peps 630, rust-rfcs 629, cosmos-sdk 153 |
| `RFC #1`, or lower case | 5 | 459 | 10 | ember-rfcs, rust-rfcs |
| No separator, `SA1000` | 5 | 18,026 | 19 | stylecop 13,832; ruff 4,178, in code spans |
| Dash or edition inside the prefix, `WSTG-INFO-02` | 3 | 3,522 | 45 | mastg 3,450 |
| Several parts, `6.2.1` | 4 | 351 | 0 | rgaa 151, rhel9-cis 112 |
| URL of the document | 17 | 2,695 | 8 | swift-evolution 776, k8s-keps 680 |
| Issue, pull request or thread, by URL or `#n` | 8 | 6,969 | 0 | ruff 3,791, ms-terminal 1,370; most name no document |
| Role, macro or shortcode, `:pep:` | 5 | 7,342 | 0 | peps 3,716, riscv-isa 2,200, hugo-docs 1,396 |
| Site path or extensionless link | 7 | 2,602 | 54 | hugo-docs 1,917, k8s-keps 469 |
| Name or title | 4 | 127 | 0 | comply-soc2 58 |
| File name in code or CI | 4 | 1,824 | 0 | stylecop 1,034, peps 774 |
| **All of these** | | **51,381** | **4,552** | **8.9 %; without stylecop, hugo-docs, peps and ruff 23.2 %** |

Kept apart, and not read but for 197 links inside one page: 525,703 in generated data (gesetze 350,937, nist-oscal 132,738, ruff snapshots 28,330, who-immz 13,198, wstg checklists 270), 22,656 in data and code written by hand (nist-oscal `src/` 17,549), 1,602 definitions, 497 to other bodies' documents, 2,483 inside one page, 4,002 images and includes.

The URL of the document is the widest unread form: 17 projects, all six that fit among them.

## 5. Replay
1,322 of 2,059 commits were replayed. 1,212 passed, 76 were refused, 34 more only for findings already there. The trials called 18 refusals right and 43 wrong, 15 undecided. They did not judge one case alike: a complete new document, with the right number, refused because nobody registered it. Five trials say right, five say wrong. I count it as one class.

| Why refused | Commits | Where |
|---|---|---|
| A real defect in the commit | 5 | ss14-docs 2, future-standards, ms-terminal, rhel9-cis |
| **A complete new document, not registered** | **36** | prom-runbooks 10, swift-evolution 6, stylecop 4, wstg 4, jabref 3, rust-rfcs 3, ember-rfcs 2, go-proposals 2, mastg, slips |
| A renamed document, not recorded | 2 | wstg |
| Wrong | 18 | hugo-docs 8, rgaa 7 (correct links); wstg 3 (a renumbering the project meant) |
| An effect of the replay itself | 15 | wstg |

**Caught, and repaired later by the project (V).** Four of the refused commits: rhel9-cis (four months later), future-standards (seven months), ss14-docs twice (within days). Seven more defects stood when a window opened: govuk-aws 2, ss14-docs 2, future-standards, who-immz, and in hugo-docs a merge conflict that stayed on a published page for 26 days.
**Caught, and still broken at the tip.** ms-terminal 4 links after three years; one each in govuk-aws, rust-rfcs, swift-evolution. All eleven of the first group are links or conflict markers. No replayed refusal caught two documents with one number.
**Slipped by, and repaired by the project.** nist-oscal 3 repairs of dead references, riscv-isa 3, rhel9-cis 34 stale control numbers, wstg 2 scenarios missing from the contents, jenkins-jep a title left as `:bulb: Title :bulb:`. **Still there.** slips, one coin type on two rows; prom-runbooks 3; ss14-docs 16 dead links or redirects; moj-modplatform 6 dead links in `.md.erb` pages; titles with another number (need 14).

## 6. The table of needs
"Alone" counts the documents that this need, and no other, keeps out. The trials often gave one document to several needs, or counted documents they did adopt: slips' 1,505 rows stood three times, multicodec's 670 three times. Those count 0 here. Strength: **strong** is run in several projects; **fair** is run in one or two; **weak** is read or inferred.

| # | Need | Projects | Alone | Mint wrong? | Citations unread | What exists (`inventory.md`) | Strength |
|---|---|---|---|---|---|---|---|
| 1 | The address of a document cites it: URL of the file, of the site, of its issue or pull request | 17 by URL, 8 by issue | 0 | no | 2,687 by URL; 6,969 by issue, most of no document here | **Open** | strong |
| 2 | A new document takes the number it is given: issue, pull request, applicant, editor, block of a category | 9 | 0 | **yes, in all 9** | 0 | `adopt` built, and worked each time; giving a number to a mint, or barring the mint, is **open** | strong |
| 3 | One numbering over several folders | 5 | 1,316 | **yes**: k8s-keps gives a number twice | 843 false findings | Ruled: limit, liftable | strong |
| 4a | Id with a space or no separator | 10 and 5 | 0 | no | 1,449 and 18,007 | **Ruled, not built** | strong; ruff's 4,178 are code spans, never read by rule |
| 4b | `RFC #1`, lower case | 5 | 0 | no | 449 | `#` as separator: limit; case: no ruling found | fair |
| 5 | Dash or edition inside the prefix | 3 | 0 | no | 3,477, and asvs 956 in mapping files | Refused by the prefix rule; no ruling found | strong |
| 6 | A number of several parts, `10.4`, `6.2.1` | 2 | 92 | not reached | 160 | Sections built; as an entry's own number **open** | fair |
| 7 | A row keeps the number it states | 4 | 0 | **yes**: slips type 0 becomes 1; riscv-isa, 3 ids wrong for good | 50 | **Open** | strong |
| 8 | reStructuredText and AsciiDoc documents | 2 | 816 | **yes**: `PEP-1` beside `pep-0001.rst` | with 9 | Postponed; other formats **open** | strong: a renamed copy adopts all 816 |
| 9 | Roles and shortcodes, `:pep:` | 5 | 0 | no | 7,342 | **Open** | strong for peps, else fair |
| 10 | A contributor who cannot push brings a numbered document | 15; 36 refused commits | 0 | no | 0 | `adopt`, drafts, `adopt_on_commit` built; nothing at the merge | the refusal strong; the fork **weak**, never run |
| 11 | First minutes: see the numbered files, name the format, draft what will land | 22 | 0 | go-proposals, asvs, mastg: the printed steps offer wrong numbers | 0 | Partly built; formats, nested folders, rows **open** | strong |
| 12 | Say "this is not for you", and check links with no registry | 11 say no; 7 links alone | 0 | no | 0 | **Open**; an empty registry is refused | strong |
| 13 | Links judged by the site's rules | 14 | 0 | no | 3,577 false findings; 370 without hugo-docs | `links.untracked` built, unnamed by `init`; the site's root and renderer **open** | strong |
| 14 | A stated number that disagrees: title or metadata against the file name | 4 | 0 | no | 0 | **Open** | fair: 11 documents, only 3 seen, as unknown ids |
| 15 | Several name shapes, or two prefixes, in one folder | 3 | 33; 159 more with need 3 | **yes** in ms-terminal | 0 | Limit | fair |
| 16 | The minted file looks like the project's own | 21 | 0 | the file, not the number | 0 | Shape built in part; title form and front matter **open** | strong, and never decisive |
| 17 | Editions and translations that repeat the ids | 3 | 633 | four adoptions for each rule | 687 | A registry for each, with ids nobody writes | fair |
| 18 | A project may renumber | 3 | 0 | wstg: the advice ties a number to another test | 0 | Limit, "ever" | strong, and against the promise |
| 19 | The counter follows a number long gone | 3 | 0 | **yes**: 832 for 576; 100 for 12; 28 for 26 | 0 | `reused` and the horizon built; `init` names neither in time | strong |
| 20 | A number with no document here, a placeholder name, another body's id | 8 | 0 | no | 61 false findings; 2 wrong bonds in jabref | Directive built; `judged = false` ruled, not built | fair |

**Merged.** `other:number-blocks` into 2. `other:links-off` into 11: `init` drafts `check_links = false` for a whole folder in 7 projects, one of them, slips, with no broken link. `other:built-copy`, `renderer`, `site-root`, `site-anchor` and `false-alarm` into 13, but for false findings that are folders (3) or placeholders (20). `no-fit`, `link-check-alone` and `registry-required` into 12. `one-template`, `number-twice` and `two-prefixes` into 15.
**Split.** `citation-form` into 1, 4a, 4b, 5, 6 and 9. `other-format` into 8 and the data formats below. `several-folders`: rgaa went to 6.

**Dropped, because the evidence does not carry them:**
- `other-format` for YAML, XML, CSV, Rust and FSH (comply-soc2, multicodec, nist-oscal, rhel9-cis, ruff, who-immz). There each thing is also inside a file, named, or numbered by another body. Reading the format would adopt nothing.
- `outside-number` in 7 projects where another body numbers things that `tessr` cannot hold. No mint is at stake.
- `own-heading-number` (gesetze, rhel9-cis). gesetze's sections already have an address, and nobody would cite it. rhel9-cis has no document.
- `named`, 15 projects. Its evidence is that names need no number, not that someone wants names in `tessr`. It goes to 12.
- `existing-duplicate`, 9 projects. One question or one `exclude` line settles it for 13 documents. Only slips' double row blocks more, with 7.
- Seen once, and small: number zero (jabref), section slugs in Japanese (future-standards), prose fences and indented lists (24 mentions), one file as document and table (slips).
- Defects, not needs: a byte-order mark hides 168 titles; a template that begins with `#` loses its files. `defects.md` holds that work.

## 7. What would change the fit of each project
The rule (I). Usable: 80 % of the numbered documents held, 40 % of the citations read. Good: 90 % held, 55 % read, and a right mint. For five projects (mastg, wstg, asvs, jabref, slips) I add what the report itself gives as a reason. I chose the thresholds so that the rule gives back the trials' verdicts for all 18 projects below, so that agreement proves nothing. A need counts as met in full. False alarms, forks and house form are not in the rule, except for jabref.

Letters, with the need's number: **L** addresses cite (1), **N** a given number (2), **F** several folders (3), **S** space or no separator (4a), **Q** `RFC #1` and lower case (4b), **D** dashed prefix (5), **P** several parts (6), **W** a row's own number (7), **X** format (8), **R** roles (9), **T** name shapes (15), **G** renumbering (18).

| Project | Becomes usable with | Becomes good with | Project | Becomes usable with | Becomes good with |
|---|---|---|---|---|---|
| ember-rfcs | L | L N | rgaa | P | P |
| go-proposals | L | L N | mastg | F D | F D T |
| rust-rfcs | L, or S Q | L N, at the edge | ms-terminal | L T | L T N |
| stylecop | S | S N | peps | X R | X R N |
| k8s-keps | F, at the edge | F L N | wstg | D G | D G |
| jenkins-jep | X | X N | asvs | W P D | W P D N G |
| slips | is usable | N, L or S, W, and one file in two roles | jabref | is usable | 10, 11 and 16 together |

cosmos-sdk, govuk-aws, moj-modplatform and swift-evolution are good already. G contradicts "never twice". So, unless that promise changes, wstg stays poor and asvs stops at usable.

**Never: not what `tessr` manages (12).** Known by a name: comply-soc2, future-standards, hugo-docs, prom-runbooks, riscv-isa's book, ss14-docs, who-immz. Numbered data that another body or a proposer owns: multicodec, nist-oscal, rhel9-cis. Generated text that nobody cites into: gesetze. Numbers being given up: ruff. Need 12 is the only one that serves them. The link check found true defects in nist-oscal, ss14-docs, rhel9-cis, future-standards and who-immz.

| Needs met | Usable or better, of 30 | Good, of 30 |
|---|---|---|
| none | 6 | 4 |
| N alone | 6 | 4 |
| L | 9 | 4 |
| L N | 9 | 7 |
| L N S | 10 | 8 |
| L N S F | 11 | 9 |
| L N S F X | 12 | 10 |
| L N S F X P D | 14 | 11 |
| every need but G | 17 | 16 |
| every need of the table | 18 | 18 |

- **Greedy order for "usable":** L gives three projects. Then every need gives one at most, so their order is a tie: P, F, S and X each work alone. D pays after F, T after L, R after X, W after P and D.
- **Best pair.** For "usable", L with any of P, S, F, X or T: 10. For "good", L N: three more, the best of all pairs. Each is worth nothing alone there.
- **If a wrong mint is never usable** (then slips is poor), N comes with L or not at all: L N makes 9 usable, any other pair 7 at most.
- **How firm.** L stays first and L N the best pair for "good" for read thresholds from 34 % to 50 % and from 50 % to 60 %. Beyond L, one project is one project.

## 8. What the trials do not show
- **The choice is not a sample.** The thirty were picked to differ, one or two of a kind. "9 of 30" says nothing of how common a kind is. Decision records, the best fit, are 3 of 30, plus cosmos-sdk.
- **Most windows touched nothing.** 36 numbered documents entered, in 10 projects. 20 windows held none. 14 projects had no refusal at all. 711 commits of ruff and 26 of hugo-docs were not replayed.
- **The promise itself was hardly tested.** The replay puts each commit after the last, so two authors never race for a number. The evidence for that is history: jabref and swift-evolution. Where two clones were tried by hand, the hook's advice moved the number to the second document (`defects.md`, 1).
- **No fork, no hosted remote, no Action was run.** Need 10 rests on project texts and merge subjects.
- **No maintainer was asked.** "What would make them refuse" is the trial's opinion. So is the word "usable".
- **No site was built.** "False" often rests on the site's configuration, read and not run. GitHub's treatment of letter case decides 174 findings.
- **No time to a configuration was measured,** in any of the thirty. Times come from a loaded machine.
- **One build was tested,** by testers told to read the guide and the inventory first. The fit of a project after a need is met was simulated, never tried, except the format (renamed copies of peps and jenkins-jep).
- **The counts of citations depend on patterns** each trial wrote for itself. Occurrences of short codes, such as ruff's, are upper bounds.
