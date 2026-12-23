# Adopting `tessr` in five existing projects

Trial of 2026-12-23, by a cloud session. `tessr` installed from main `eac7a81` (`tessr --version`:
`0.1.0.dev6+unreleased, build aa82d72767af`). 4 cores, 15 GB, Python 3.13, no native build of the engine's parts.

Every project ran in a throwaway clone with a local bare remote, its real remote removed. No `tessr` command ran in
this repository.

**In short.** Decision records adopt in minutes and well. The four other projects each number something `tessr`
cannot take as it is: a pull request's number, an issue's number in nested folders, a three-part requirement, a table
row's own key. The checks that ran were fast. Most alarms about citations were false, and most real citations were not
read.

| Project | Kind | Commit tried | Adopted | Fit |
|---|---|---|---|---|
| alphagov/govuk-aws | decision records | `81ee9f6e91fd` | 38 of 38 | good |
| kubernetes/enhancements (KEPs) | enhancement proposals | `4bc1288ebf59` | 681, by a workaround | poor |
| rust-lang/rfcs | requests for comments | `8d5464536b47` | 647 | poor |
| OWASP/ASVS 5.0 | specification, numbered requirements | `55c2dab2cbfc` | 17 chapters, 0 of 345 requirements | wrong unit |
| satoshilabs/slips | table of numbered rows, SLIP-0044 | `465d3434a87d` | 23 documents, 0 of 1505 rows | documents good, table refused |

Two more were probed only, for scale and format: ethereum/EIPs (996 documents) and python/peps (reStructuredText).

**How to read the evidence.** I ran the govuk-aws trial, the two probes, all timings, and the commands marked
[checked]. One agent for each other project ran the rest and reported its commands and output; I re-ran only what is
marked. Unmarked claims under "By project" for those four are the agents' measurements.

# Part 1. Verified

## 1. Time of `tessr check` [checked]

One project at a time, on a fresh clone, after `tessr setup hooks` and `tessr system fetch`, with that clone's engine
stopped. "First" includes starting the engine and reading the history. "Warm" is five repeats. The trees are the
adopted projects after their trials.

| Project | Files | Commits | First | Warm |
|---|---|---|---|---|
| govuk-aws | 406 | 4 200 | 1.6 s | 0.26 to 0.30 s |
| slips | 55 | 2 023 | 1.6 s | 0.24 to 0.30 s |
| ASVS | 498 | 3 324 | 5.5 s | 1.13 to 1.30 s |
| rfcs | 683 | 8 472 | 5.4 s | 0.63 to 0.71 s |
| enhancements | 2 317 | 11 919 | 23.2 s and 23.7 s | 1.13 to 1.57 s |
| EIPs (probe) | 1 545 | 8 245 | 6.4 s | 0.83 to 0.97 s |
| peps (probe, nothing adopted) | 921 | 11 751 | 2.2 s | 0.26 to 0.30 s |

Speed is no reason to refuse the tool. Memory may be: see defect D4.

## 2. Findings on the untouched documents

Everything was classified, nothing sampled. "Hidden" are links that the drafted `check_links = false` leaves
unjudged; they were counted by removing that line in a scratch copy, or from `tessr status`.

| Project | Findings | True | False alarm | Undecided or noise |
|---|---|---|---|---|
| govuk-aws [checked] | 4, and 1 hidden | 5 | 0 | 0 |
| enhancements | 217 | 143 | 61 | 13 undecided |
| rfcs | 4, and 310 hidden | 52 | 7 | 80 undecided, 175 noise |
| ASVS | 0 | 0 | 0 | 0 |
| slips | 160 | 0 | 160 | 0 |

By code, the 217 of enhancements are 68 `E-LINK-TARGET` (all true), 77 `E-LINK-ANCHOR` (68 true, 9 undecided) and
72 `E-CITE-UNKNOWN` (7 true, 61 false, 4 undecided). **Citations are where the false alarms are, links are where
the value is.**

In rfcs, the 80 undecided anchors differ from their heading only by case (`[Type](#Type)`), and nobody checked how
the published book treats them; the agent had counted them true. The 175 are link definitions that no text uses, such as
`[alternatives]: #alternatives`.

### The false alarms, with their lines

| Project | Count | Example | Why it is false |
|---|---|---|---|
| slips | 148 + 7 | `slip-0027/vectors.json`; `slip-0027/testvectors.py:152` `["SLIP-9999", "60", "2", "ML-DSA-44"],` | labels in test vectors |
| slips | 3 | `slip-0021.md:50`, and `:108` twice: `m/"SLIP-9999"/"Storage cache encryption key"` | example labels |
| slips | 2 | `README.md:23` `SLIP-0018`, `README.md:31` `SLIP-0026`, both "reserved" | numbers reserved on purpose |
| enhancements | 44 | `keps/…/3716-…/README.md:830` `[KEP-3693](https://github.com/kubernetes/enhancements/issues/3693)` [checked] | the proposal exists as an issue or a pull request |
| enhancements | 10 | `keps/…/6089-…/README.md:148` `[KEP-666](https://github.com/kubernetes-sigs/lws/pull/979)` [checked] | another project's proposal |
| enhancements | 4 | `0000-cloud-provider-template/kep.yaml:21` `- KEP-1` | placeholder |
| enhancements | 3 | citations of KEP-752 | its folder is `0752-endpointslices`, which could not be adopted |
| rfcs | 2 | `text/3681-default-field-values.md:1598` and `:1603`, `[RFC-3683]: https://github.com/rust-lang/rfcs/pull/3683` [checked: 1598] | names a pull request |
| rfcs | 5 | `text/0048-traits.md:501, 571, 577, 728, 745`; heading `:682` `## Alternatives and downsides { #alternatives }` [checked: 682] | an explicit anchor written with spaces is not read |

The full lists stayed in this session's container, which is not kept.

The same pattern holds in EIPs [checked]: 27 findings. Of the 14 citation lines I read, 10 carry the URL of an
issue or pull request, as `EIPS/eip-1344.md:40` `[EIP-901](https://github.com/ethereum/EIPs/issues/901)`.

### True findings worth having

- govuk-aws [checked]: `docs/guides/environment-provisioning.md:26` and `:32` link to headings that do not exist,
  `docs/guides/getting-started.md:61` to a missing `styleguide.md`, `terraform/README.md:5` to a missing
  `.terraform-version`, and record 35, line 27 (hidden) to a missing `main.tf`.
- enhancements [checked]: `keps/sig-apps/2232-suspend-jobs/README.md:61` is titled `# KEP-2322: Suspend Jobs`.
- rfcs: `text/1589-rustc-bug-fix-procedure.md:109` still reads `[guidelines]: LINK_TO_THIS_RFC`.

### What `check` does not read

A silent miss costs a project more than a false alarm: `✓ 0 findings` reads as "the references are sound".

| Project | How it cites | Occurrences | Read |
|---|---|---|---|
| rfcs | `RFC 1234` | 629 [checked] | no |
| rfcs | `rfcs/pull/N` URLs (718 of them a document's own) | 1 178 | no |
| rfcs | `RFC-1234` | 14 | yes |
| ASVS | `V6.2.1` | 12 954 [checked] | no |
| ASVS | `v5.0.0-1.2.5`, outside the generated exports | 958 [checked] | no |
| enhancements | full URLs to a proposal's folder | 586 | no |
| enhancements | `KEP-1234` | 1 274 | yes |
| peps | `` :pep:`8` `` roles | 3 670 [checked] | no |
| EIPs | `EIP-1234` | 4 825 [checked] | yes |

EIPs writes ids as `tessr` does, and there it works at scale: 996 documents adopted in 1.7 s, once `init`'s
commented proposal was declared by hand.

## 3. By project

### govuk-aws, decision records [checked]

- **Found without help:** the folder, the template `{n:04}-{title}.md`, and the prefix `ADR`, taken from two links
  rather than from the folder's name. Enter at every question was right. Number 34, a gap, is never granted.
- **Decisions the guide does not help with:** a minted title is `# ADR-40 — …`, where the project writes `# 40. …`
  with a date and a status; nothing says how to keep the house form.
- **Trial:** `ADR-73` and `ADR-10.verdict` were refused, naming the sections that exist. A pure `git mv` was
  followed. Rename plus rewrite was refused, and the printed `tessr relink` worked. Three simultaneous mints in two
  clones gave 41, 44, 45 and 42, 43, 46; the branches merged with no conflict.
- **What went wrong:** renaming record 33 broke the link in record 3, line 21, and `check` printed `✓ 0 findings`.
  See change 1.
- **Would make its maintainers refuse:** little. They have `adr-tools`; `tessr` asks for a hook in every clone and
  leaves titles in two styles.

### kubernetes/enhancements, proposals numbered by issue

- **Found without help:** almost nothing. `init --plan` proposed `keps/sig-release: 5 numbered documents` [checked],
  five date-named files, and missed the 686 `<n>-<slug>/README.md`. For one group's folder, `setup declare
  keps/sig-node` found `{n}-{title}/README.md` and 139 numbers at once.
- **Decisions the guide does not help with:** one numbering spread over several parent folders; numbers issued by an
  external tracker. The workaround adopts one folder at a time by changing the template 31 times: 34 commits and an
  826-line, 48 KB configuration [checked: size].
- **Trial:** the broken citation was refused. A proposal outside the one folder the template names cannot be renamed
  (`E-ENTRY-NAME`). Mints were distinct (6536 to 6541) and merged cleanly.
- **Would make its maintainers refuse:** the number is the GitHub issue's, so a mint takes a number a real issue will
  get. A new proposal in any other group needs a configuration change landed first. Citing a proposal still under
  review is an error, and that is normal practice there.

### rust-lang/rfcs, numbered by pull request

- **Found without help:** the template, the duplicate 2071, the companion files of 3392, two numbers deleted in
  history. The prefix RFC is proposed only in the dialogue.
- **Decisions the guide does not help with:** a registry whose numbers always come from the host. `UG-17` says to name
  the file and adopt it, one document at a time; no chapter describes that as a way of working.
- **Trial:** `mint` gave 4033, the highest plus one, which a future issue or pull request will also be. Citations
  broken on purpose were refused; a dead relative link in a new document was not reported. Renames broke five links in
  silence: `tessr status` went from 310 to 313 unjudged links [checked: 313], and two were URLs. Mints were distinct
  and merged cleanly.
- **Would make its maintainers refuse:** they could never use `mint`; 14 of their citations are in the form read; a
  clone of a fork cannot commit once the hook is installed.

### OWASP ASVS, numbered requirements

- **Found without help:** nothing. `14 folders of documents, none numbered or recognised` [checked].
- **Decisions the guide does not help with:** two numbers in one file name. `0x{n:02}-{title}.md` reads the `0x`
  number as decimal and adopts "V6 Authentication" as `V-15`, with no warning. The form that works,
  `syntax = "V{n}.{label} "`, is never proposed.
- **What was lost:** `V-6.2` resolves; `V-6.2.1`, the unit everyone cites, does not [checked]. Deleting requirement
  6.2.1 commits without a word [checked]; the agent found it cited in three mapping files.
- **Trial:** break refused, rename followed, relink worked, mints distinct, merge clean.
- **Would make its maintainers refuse:** the tool does not see what they number. `V-6.2` is one more notation. Minted
  titles (`# V-18 — …`) do not match their exporter's pattern. Each major version renumbers.

### satoshilabs/slips, a table of numbered rows

- **Found without help:** the 23 documents at the repository root, `slip-{n:04}.md`, each at its own number.
- **Decisions the guide does not help with:** the table, all of it.
  - A file cannot be both a document and a table of rows, even when excluded from the first registry. `UGD-15` says
    so; `UG-12` does not.
  - Coin type 1019 is there twice, GEEQ and ZENO (`slip-0044.md:1092-1093`) [checked]. That one true finding blocks
    every adoption, and neither debt nor an ignore item lifts it. The project forbids altering rows.
  - In a scratch copy with that cell changed, rows take the next number and not their own: coin type 60 becomes
    `COIN-61`. `mint` appends at the end of a table that must stay sorted.
- **Trial, on the documents:** break refused. No rename could be committed (`E-ENTRY-NAME`), because at the root the
  template leaves no room for another name. Mints were distinct; the branches conflicted only in the README's table.
- **Would make its maintainers refuse:** applicants choose the coin type, so a second number, one off, is a danger.
  Outside authors add rows by hand from forks, and each such row would be refused until someone with push access
  adopts it. 160 false alarms on the first day.

### python/peps, probe only [checked]

`tessr` reads `.md` files as documents and nothing in `docs/user-guide`, `docs/user-guide-depth` or the README names
`.rst`. `init` says `No folder of documents`. `setup declare peps --prefix PEP` succeeds, never says that it found no
document among 749, and then `tessr mint peps "A new PEP" --plan` offers `PEP-1`, which `peps/pep-0001.rst` already is.

## 4. Defects met

- **D1. A fork grants numbers again [checked].** After an adoption and before the first mint lands, a remote without the
  ledgers creates a new one silently. In a two-document example, `alpha.md` was `D-1` upstream, and in the fork `tessr mint
  d "Gamma"` printed `D-1`; adopting then renumbered the others. In a fork of the adopted EIPs, `mint` granted
  `EIP-8566`, the next number upstream too. Once a mint has landed, `E-ALLOC-ABSENT` refuses with a good `next:`
  line, as it did in govuk-aws.
- **D2. Two ids for one row, and a green check [checked].** In a table registry (`key = "text"`), clone A runs `tessr
  mint codes 7` and pushes; clone B fetches the ledgers and runs the same: `CODE-2`, then `CODE-3`. The union merge
  keeps one row, both ids resolve to `codes.md:6`, and `tessr check` prints `✓ 0 findings`.
- **D3. `init --plan` and `init` disagree [checked].** On rfcs the plan ends in `would write
  .tessera/registries.toml:`. Enter at every question prints `nothing declared` and writes nothing.
- **D4. Engines pile up [checked].** Each working tree keeps an engine of about six processes for ten minutes. After 14
  minutes of this trial, 234 processes of 46 trees held about 15 GB of summed resident memory (shared pages counted
  more than once), eight of them for deleted folders, and the kernel killed one of 797 MB. Stopping them freed 12 GB.
  One tree of enhancements takes about 600 MB. Someone with many worktrees or agents will meet this.
- **D5. A repair that does nothing [checked].** After a template changes folder, `E-ENTRY-NAME` prints `next: move it
  back: git mv k/a/1-x/README.md k/a/1-x/README.md`.
- **D6. A `next:` that leads to a refusal [checked].** For a new `text/2005-foo.md` where 2005 is taken, the hook says
  `tessr adopt text/2005-foo.md --plan`, which refuses `E-ADOPT-NUMBER-TAKEN`.
- **D7.** `adopt --plan` ignored the number in a nested folder's name: `would adopt KEP-376
  keps/sig-node/1287-in-place-update-pod-resources/README.md`.
- **D8.** `init` writes `check_links = false` for a root registry though no link would be refused, and `tessr status`
  then advises removing it [checked: the advice].
- **D9.** `setup detect --plan` proposes deleting a working label form when file names state no number.

# Part 2. The five changes that would help the most projects

1. **Draft broken links as debt, not as `check_links = false`.** One broken link in one record of govuk-aws turned off
   the links of all 38, so the first rename broke a reference under a green check. The other files' broken links
   were already drafted as debt per file. With the links judged, the same rename was refused at the right line
   [checked]. `tessr fix` could then also rewrite links to a file it already follows; it planned nothing there.
   *Helps govuk-aws, rfcs, slips, EIPs.*
2. **Support numbers that come from elsewhere.** A setting that says the number is the issue's, the pull request's or
   the applicant's: `mint` takes a given number, the hook adopts a new file at the number it states, and a citation of
   a number with no file yet is a notice. Give it a user guide chapter with a pull request from a fork as its example.
   *Helps rfcs, enhancements, the coin table, and probably EIPs.*
3. **Judge a citation as the project writes it.** First, do not judge an id that is the text of a link to a URL: the
   link already says what it names. That matches 44 of the 72 citation findings of enhancements and 12 of the 21 of EIPs
   [checked, by a script on the lines].
   Then let a registry declare other forms it is cited by: `RFC 1234`, `V6.2.1`, a URL pattern.
   *Helps enhancements, rfcs, EIPs, ASVS, peps.*
4. **Make `init` and `setup declare` say what they saw and cannot take.** "749 numbered `.rst` files, not read";
   "686 numbered folders under 31 parents"; "345 numbered table rows"; "file names state two numbers, 0x15 and V6".
   Refuse a mint whose number a file already states. Then accept a template that spans parents,
   `*/{n}-{title}/README.md`. *Helps enhancements, ASVS, slips, peps.*
5. **Let a row keep its own number, and address numbers of several parts.** Coin type 60 must be 60 and requirement
   6.2.1 must resolve inside its chapter. Without this, `tessr` is no use to a specification or a register. Let one
   known duplicate stand as debt instead of blocking every adoption. *Helps ASVS, slips.*

D1 and D2 come before all five: each breaks the promise that no two documents get the same id, and one id names one
thing.

# Part 3. Inferred, not verified

- That a GitHub fork lacks the ledgers. My forks were local bare copies holding only branches.
- What maintainers would think. No one was asked; the reasons come from their files and from the trials.
- That proposals cited by an issue or pull request URL exist: judged from the URL, never opened.
- That a minted number will collide with a future GitHub number: it follows from how GitHub numbers, not from a test.
- The effect of the five changes. Only the refused rename in change 1 was tried.
- That sites resolve links without extension, as `[EIP-2718](../../EIPS/eip-2718)`. No site was built.

# Part 4. Not covered

- The untouched-tree times: `check` was timed after the trials, whose few added documents are in the trees.
- The four agents' counts were spot-checked, not redone. Their sorting of findings is one reader's judgement.
- EIPs and peps had no trial of branches, renames or two clones, and their findings were not fully classified.
- The pull request check in CI, protected branches, `tessr setup agents`, editors, names and glossaries.
- Drafting, beyond one attempt in slips; `policy.adopt_on_commit`, which may ease change 2.
- Windows, macOS, the released build of `tessr`, and the engine's native parts.
- ASVS 4.0 in most languages; translations were tried in a scratch copy for English, German and Arabic only.
