# Thirty public projects for the trial of tessr

Measured on 2026-12-23. 30 bare clones, 2794 MB in all, full history of the default branch, no remote. They are in `/tmp/claude-0/s/749649225957/scratchpad/trials/src/`. The tip, the patterns, the citations with file and line, and the window commits are in `projects.json`.

- **Numbered**: distinct ids found by the pattern in `projects.json`; "named" means that the project keys its documents by name, with no number.
- **Window**: the most recent 30 days that hold at least 5 mainline (first-parent) commits touching documents. A merged pull request counts once. `from_sha` is the state before the window.
- **New / ren.**: document files added and renamed in the window, summed over its commits. A project marked * is in the earlier trial.

| Project | Category | Lang. | Numbered | How issued | Commits | MB | Window (end) | Doc commits | New / ren. |
|---|---|---|---|---|---|---|---|---|---|
| [govuk-aws](https://github.com/alphagov/govuk-aws)* | decision records (adr-tools) | en | 38 | next integer, by adr-tools on the author's machine | 4193 | 73 | 2020-07-14 | 5 | 0 / 0 |
| [jabref](https://github.com/JabRef/jabref) | decision records (MADR, in a code repository) | en | 87 | next integer chosen by the author (no written rule found) | 25653 | 291 | 2026-12-22 | 32 | 6 / 0 |
| [moj-modplatform](https://github.com/ministryofjustice/modernisation-platform) | decision records (own house style) | en | 45 | next integer chosen by the author (no written rule found) | 23700 | 44 | 2026-12-21 | 17 | 0 / 0 |
| [k8s-keps](https://github.com/kubernetes/enhancements)* | enhancement proposals, numbered by issue | en | 641 | GitHub tracking-issue number | 11877 | 64 | 2026-12-21 | 14 | 0 / 2 |
| [go-proposals](https://github.com/golang/proposal) | enhancement proposals, numbered by issue | en | 90 | GitHub issue number of the proposal | 406 | 9 | 2024-11-14 | 7 | 2 / 0 |
| [rust-rfcs](https://github.com/rust-lang/rfcs)* | requests for comments, numbered by pull request | en | 647 | number of the pull request that proposes it | 8462 | 14 | 2026-12-22 | 5 | 3 / 0 |
| [ember-rfcs](https://github.com/emberjs/rfcs) | requests for comments, numbered by pull request | en | 266 | number of the pull request that proposes it | 3336 | 9 | 2026-12-15 | 5 | 2 / 0 |
| [swift-evolution](https://github.com/swiftlang/swift-evolution) | enhancement proposals, own sequential numbers | en | 575 | sequence number per series; who gives it is not written in the repository | 8244 | 19 | 2026-12-22 | 35 | 6 / 3 |
| [peps](https://github.com/python/peps) | proposals in reStructuredText | en | 749 | author takes a free number, an editor confirms it (PEP 1) | 11750 | 33 | 2026-12-23 | 25 | 2 / 0 |
| [asvs](https://github.com/OWASP/ASVS)* | standard with numbered requirements | en, plus 8 translations | 345 | chapter.section.requirement position, set by the editors | 3314 | 154 | 2026-12-08 | 7 | 0 / 0 |
| [mastg](https://github.com/OWASP/mastg) | test cases (linked to a standard) | en | 1005 | provisional id in the pull request (MASTG-TEST-0x01), real id given by the team at merge (.github/instructions) | 10764 | 433 | 2026-11-24 | 5 | 10 / 0 |
| [wstg](https://github.com/OWASP/wstg) | test plans and test cases | en | 135 | category and position, set by the editors | 1675 | 29 | 2026-12-23 | 106 | 5 / 74 |
| [prom-runbooks](https://github.com/prometheus-operator/runbooks) | runbooks | en | named (108) | no number: the alert name is the key | 131 | 1 | 2023-02-13 | 16 | 72 / 0 |
| [nist-oscal](https://github.com/usnistgov/oscal-content) | security controls (NIST OSCAL) | en | 1196 | family and position, set by NIST | 444 | 94 | 2026-10-22 | 11 | 6 / 0 |
| [rhel9-cis](https://github.com/ansible-lockdown/RHEL9-CIS) | security controls (CIS benchmark) | en | 350 | position in the CIS benchmark, an outside body | 1453 | 3 | 2025-10-16 | 5 | 0 / 0 |
| [comply-soc2](https://github.com/strongdm/comply) | security controls (SOC 2 policy set) | en | 61 | AICPA criterion number, an outside body | 240 | 7 | 2018-12-17 | 5 | 0 / 0 |
| [ms-terminal](https://github.com/microsoft/terminal) | specifications in Markdown inside a code repository | en | 44 | GitHub issue number | 5168 | 140 | 2023-12-05 | 6 | 1 / 0 |
| [gesetze](https://github.com/bundestag/gesetze) | legal text | de | 6636 | section number, set by the legislator | 531 | 443 | 2013-01-11 | 38 | 48 / 0 |
| [who-immz](https://github.com/WorldHealthOrganization/smart-immunizations) | medical and health text | en | 505 | process letter, step and table, set by the WHO authors | 1059 | 108 | 2025-11-25 | 21 | 16 / 196 |
| [ss14-docs](https://github.com/space-wizards/docs) | game design documents | en | named (36) | no number: a file name in a proposals folder | 742 | 33 | 2026-12-21 | 25 | 8 / 0 |
| [hugo-docs](https://github.com/gohugoio/hugoDocs) | documentation site | en | named (1029) | no number | 15823 | 185 | 2026-12-22 | 138 | 27 / 0 |
| [cosmos-sdk](https://github.com/cosmos/cosmos-sdk) | monorepo with docs in many packages | en | 60 | next integer, chosen by the author (docs/architecture/PROCESS.md) | 16111 | 294 | 2026-12-18 | 10 | 0 / 0 |
| [rgaa](https://github.com/DISIC/accessibilite.numerique.gouv.fr) | standard with numbered requirements, not in English | fr | 106 | theme.criterion.test position, set by the administration | 937 | 21 | 2023-04-18 | 19 | 11 / 1 |
| [future-standards](https://github.com/future-architect/coding-standards) | guide not in English | ja | named (13) | no number: headings | 348 | 8 | 2025-02-20 | 5 | 0 / 0 |
| [slips](https://github.com/satoshilabs/slips)* | registry kept as a table | en | 1357 | SLIP: maintainers; coin type: a free value chosen in the pull request | 2018 | 3 | 2026-12-21 | 28 | 1 / 0 |
| [multicodec](https://github.com/multiformats/multicodec) | registry kept as a table | en | 670 | a free hexadecimal code chosen in the pull request, "first come, first assign" (README) | 371 | 1 | 2026-12-22 | 6 | 0 / 0 |
| [jenkins-jep](https://github.com/jenkinsci/jep) | AsciiDoc | en | 67 | given by an editor when the draft is approved (JEP-1) | 1184 | 9 | 2025-12-07 | 10 | 0 / 0 |
| [riscv-isa](https://github.com/riscv/riscv-isa-manual) | AsciiDoc | en | named (1926) | no number: named anchors | 4778 | 42 | 2026-12-20 | 65 | 4 / 0 |
| [stylecop](https://github.com/DotNetAnalyzers/StyleCopAnalyzers) | error-code and lint-rule catalogue | en, plus cs, ru, zh | 210 | number in a block per category; how it is chosen is not written in the repository | 6345 | 26 | 2026-12-23 | 10 | 16 / 0 |
| [ruff](https://github.com/astral-sh/ruff) | error-code and lint-rule catalogue | en | 987 | upstream linter code, or next number in the RUF block | 19260 | 204 | 2026-12-23 | 72 | 3 / 105 |

## Why each one

- **govuk-aws**: adr-tools house style in an infrastructure repository; once maintained, now quiet.
- **jabref**: MADR records beside a Java application, cited from docs and from source comments.
- **moj-modplatform**: records with emoji status and a hand-kept index, in a very busy Terraform repository.
- **k8s-keps**: largest proposal set with issue numbers; a directory per proposal, with yaml metadata.
- **go-proposals**: issue-numbered like KEPs, but flat files and citations by URL; low traffic.
- **rust-rfcs**: the reference pull-request-numbered process; files go from 0000- to their number.
- **ember-rfcs**: same numbering as Rust, with stage front matter and imported ember-cli and ember-data RFCs that share numbers.
- **swift-evolution**: sequential numbers not tied to an issue or pull request, plus a second series (ST) in a subfolder.
- **peps**: reStructuredText with a dedicated citation role and chosen, non-sequential numbers.
- **asvs**: requirements are table rows, renumbered between editions and copied into translations.
- **mastg**: several id series that cite each other with @ID, and cite the MASVS standard.
- **wstg**: test guide whose id (WSTG-INFO-02) differs from its file number, both changed by the version 5 move.
- **prom-runbooks**: one page per alert, named not numbered; once maintained, now quiet.
- **nist-oscal**: control ids inside generated XML, JSON and YAML, with almost no prose.
- **rhel9-cis**: external control numbers used as keys in Ansible tasks; renumbered at each benchmark edition.
- **comply-soc2**: policy and procedure documents that name in front matter the criteria they satisfy; once maintained.
- **ms-terminal**: specs keyed by issue number in paths that hold # and spaces, among C++ sources.
- **gesetze**: German federal law, one file per act, cited by section sign; huge files, one bulk update per commit; once maintained.
- **who-immz**: WHO immunisation guideline: business processes, decision tables and indicators with structured ids.
- **ss14-docs**: Space Station 14 design documents and proposals, named not numbered, merged by review.
- **hugo-docs**: plain documentation site, dense links by site path, no numbered document: a negative case.
- **cosmos-sdk**: README files in many Go modules, a docs tree with numbered pages, and ADRs cited from both.
- **rgaa**: French accessibility criteria, one folder per criterion and one file per test.
- **future-standards**: Japanese coding standards in long files, with links to Japanese heading anchors.
- **slips**: numbered proposals, one of which (SLIP-0044) is itself a registry with a row per coin.
- **multicodec**: one CSV file, hexadecimal codes, almost no prose.
- **jenkins-jep**: AsciiDoc proposals, a directory per number, number blocks by type.
- **riscv-isa**: a specification as one book: AsciiDoc anchors and cross-references instead of numbered files.
- **stylecop**: one page per numbered rule, with full translated copies that repeat the same ids.
- **ruff**: codes allocated in Rust source, with the documentation in doc comments, not files.
