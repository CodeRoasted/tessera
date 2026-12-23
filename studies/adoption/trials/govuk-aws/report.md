# Trial: `govuk-aws` (alphagov, Terraform repository, records made with `adr-tools`)

**Verdict: good fit.** Enter at every question adopts all 38 records at the numbers they already have, and every one of
the 5 findings is a real dead link. What it does not give is what this project writes: a minted record does not look like
theirs, and 5 of their 13 references are not read.

Tried at `81ee9f6e`, `tessr` build `3a7544fe983f`. All below was shown by a command, unless marked inferred.

## First ten minutes
`tessr init`, Enter eight times, 7.8 s (machine under load). It proposed what a maintainer would want:

    docs/architecture/decisions: 38 files. Declare it as a registry? [Y/n]
      prefix [ADR]: 2 links name a file of docs/architecture/decisions as ADR <n>, each its own number (the folder's name gives DEC)
    drafted decisions at docs/architecture/decisions: 38 files, {n:04}-{title}.md, links not judged
      38 numbered, ADR-1 to ADR-39
    held: 1 token writes ADR <n> with a space; Tessera reads an id written with a dash, so it cites nothing

After the commit and push it asks for: `adopted 38 in decisions`, `skipped ADR-34: tessr mint never grants it` (true: no
file holds 34). `tessr check` then passes with 4 findings as debt.

- True and useful: the count, the prefix with its evidence, the gap at 34, the naming.
- **Enter leaves a good state, with one hidden loss.** "links not judged" is three words at the end of a line. It means
  `check_links = false` for the whole folder. The reason is one dead link in one record (`0035`, line 27). `init` never
  says how many links that stops judging, nor why. It is also the opposite of what it does elsewhere: three other files
  with dead links become debt, file by file. For this project it switches off the one thing the check reads there,
  because its records cite each other only by links.

## The configuration (`config/registries.toml`)
| Question | Does the guide answer? | Settled |
|---|---|---|
| Which prefix, `DEC` or `ADR`? | Yes, UG-2.1 | kept the proposal, `ADR` |
| Keep `check_links = false`? | Partly: UG-15.3 says what the key does; no chapter says `init` may draft it, or why | removed it; `0035` added to the debt list |
| Dead links outside: debt, history, exclude, fix? | Yes, UG-2.2 | debt, 4 files |
| Must a new record hold the project's sections? | Yes, UG-14: `tessr setup detect decisions --shape` | added; `✓ 0 findings` with it |
| How will `ADR 10` be read? | Yes, UG-2.1: it is not | nothing to set |

The harness ran before `0035` and the shape were added, so `0035` shows there as blocking. The final file was run by hand: `✓ 0 findings`, `debt: 5 findings in 4 files`.

## Findings: 5, all true
| Where | What | Proof |
|---|---|---|
| `0035-bouncer…md:27` | link to `infra-public-services/main.tf` | deleted in `54e05ce9` |
| `environment-provisioning.md:26` | `#cloning-the-repositories` | section removed in `259a4a39` |
| `environment-provisioning.md:32` | `#deploy-the-puppet-code-and-secrets` | no such heading |
| `getting-started.md:61` | `styleguide.md` | deleted in `14aa8be8` |
| `terraform/README.md:5` | `../.terraform-version` | deleted in `405b225e` |

Not reported, and wrong: the records numbered 33 and 35 by their file names are titled `# 3. Networking Outline` and
`# 3. Bouncer Public Load Balancer Configuration`. `tessr brief` repeats it: `ADR-33 "3. Networking Outline"`. Nothing
compares the number in the title with the number in the name.

## Citations: 13 places, 8 read
| Form | Example | Citing | Read |
|---|---|---|---|
| relative link to the file | `[…](0010-terraform-directory-structure.md)` | 7 | 7 |
| link from the repository root | `(/docs/architecture/decisions/0009-…)` | 1 | 1 |
| absolute URL to its own GitHub file | `https://github.com/alphagov/govuk-aws/blob/master/…/0017-…md` | 3 | 0 |
| `ADR n` in plain text | `The data portion of ADR 0010 will now be` | 1 | 0 |
| `RFC 0015`, a slip for a record | `environment-provisioning.md:251` and its definition, 256 | 2 | 0 |

`ADR 10`, `ADR #0033`, `[0003]` and `[10. Terraform…]` also occur as the text of links; there the link is read, not the
text. All 8 reads are links, none is a Citation, so none names a section.
The URL and its reference line name one record (`0015`) at two lines, counted twice.

## Replay: 15 commits of June and July 2020, 15 pass, 0 refused
- No commit touched a record, so the window tests the links only.
- Already reported at the window's start, as debt: two dead links to `architecture/decisions`. The project repaired both
  in the window's first commit, "Fix links in env provisioning doc". The check would have shown them when written.
- Commit 13, a rewrite of the provisioning guide, added a dead anchor (`#cloning-the-repositories`). It passed, since
  the file was debt, and was recorded as debt growth. It is still broken at the tip four years later.

By hand on the tip:

    $ tessr mint decisions "Use Mountebank for tests"
    ADR-40	docs/architecture/decisions/0040-use-mountebank-for-tests.md

Number and name are right. Without a shape the content is one line, `# ADR-40 — Use Mountebank for tests`. With the
shape it adds `## Status`, `## Context` and `## Consequences`, empty, but not `## Decision`: one record of 38 lacks it, so
the proposal marks it optional and mint writes required sections only. The project's records open `# 40. Use Mountebank for tests`, then `Date:`, `## Status`, `## Context`, `## Decision` (37 of 38), `## Consequences`.
- Renaming the cited record 15: refused, `E-LINK-TARGET` in `0004` (right).
- Deleting the cited record 10: refused, `E-ENTRY-UNBOUND` and the two dead links (right).
- A record made by hand as `adr new` makes it: refused, `E-ENTRY-UNREGISTERED`; `tessr adopt <file>` gives it 41 (right).
- `ADR 0099` in prose is silent; `ADR-99` is refused. The project writes the first form.

## Needs
| Need | Count | Evidence |
|---|---|---|
| `house-form` | every minted file | first line `# ADR-40 —` where all 38 have `# 40.`; no `Date:`; a shape gives three of the four sections |
| `citation-form` | 5 of 13 places unread | 3 URLs (one is the definition of `RFC 0015`), 1 `ADR 0010`, 1 `RFC 0015` in prose |
| `other:links-off` | 1 finding hidden | `check_links = false` drafted for a folder over one dead link |
| `other:title-number` | 2 records | file says 33 and 35, title says 3 |

`fork-contributor`: not shown here; the team pushes to its own repository (inferred from the merge subjects).

## What would make its maintainers refuse
They already have `adr new`, which writes the number, the date and the sections. `tessr mint` gives less, under a
foreign title; UG-10.5 says they may keep `adr new` and adopt its file, which worked. The gain is the shared counter, and this repository gained one record after June 2020.

## Not covered
Two clones minting at once; the GitHub Action; time a person needs to read the guide (not measured).
