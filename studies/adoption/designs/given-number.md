# `given-number`: numbers that come from elsewhere, and authors who cannot push

**The chosen design, 4, weakens the promise in one window.** A document states the number it was given and its pull request
passes. After the merge a maintainer runs `tessr sync`, and the Ledger grants the number. A landing not recorded yet is
seen from the commits since the last recording, even deleted or hidden by a new configuration. **Three things are not seen
before the recording**: a forced push that drops the landing; a deletion that a `git pull` and `git push` then hides; a move,
unchanged, to another number. After one of them, a second document can take the number. The window lasts until somebody
runs `tessr sync`, and the Default branch's check is red all that time. Design 1 has no window, at the price of an act
before each merge.

**The owner answered on the job that would record by itself: not now** (2026-12-23). It is an alternative here, with its risk.
Nothing in the contract builds it or needs it.

Contract: `docs/adr/ADR-draft-a47165-1.md` and 17 criteria, AC-draft-a47165-2 to AC-draft-a47165-18, named below by
their last number. `given-number-answers.md` answers both reviews. **V**: a command showed it. **I**: inferred. What a
design prints is proposed, never run.

## The need
- Need 2: 9 projects, a mint wrong in all 9 (ember-rfcs, go-proposals, jenkins-jep, k8s-keps, ms-terminal, peps, rust-rfcs,
  slips, stylecop). Need 10: 15 projects; 36 of the 76 refused commits were complete documents that nobody had registered.
- **This piece answers 12 of those 36**: stylecop 4, rust-rfcs 3, ember-rfcs 2, go-proposals 2, slips 1. The other 24 are in
  projects that count, or that number nothing: prom-runbooks 10, swift-evolution 6, wstg 4, jabref 3, mastg 1. They
  should not declare the key: a mint prevents what it only detects.

**How often is one number stated twice?** (V, `trials/given-number/sim.py` in the scratchpad: `git log --first-parent
--no-renames --diff-filter=AD` of the pinned clones, 2026-12-23. Events, not numbers.)

| Project | Numbers landed | Landed as `0000` | A second file beside the first | First gone, another took it | New path in one commit |
|---|---|---|---|---|---|
| rust-rfcs | 649 | 205 | 1 | 1 | 7 |
| ember-rfcs | 271 | 55 | 11, on 6 numbers | 2 | 4 |
| go-proposals | 89 | 0 | 2 | 0 | 1 |
| k8s-keps | 693 | 4 | 1 | 0 | 24 |
| ms-terminal, flat files | 20 | 0 | 1 | 0 | 0 |
| jenkins-jep, peps, slips, stylecop | 1,046 | 4 | 0 | 0 | 0 |
| swift-evolution, for comparison: an editor counts | 576 | 47 | 27 | 4 | 11 |

## Today (V, `today.sh`, `recorded.sh`, same folder)
| Step, on a toy with `text/0001-one.md` and `candidates = "named"` | What is printed |
|---|---|
| `tessr mint text "My awesome feature" --plan`, highest number 4030 | `would mint RFC-4031	text/4031-my-awesome-feature.md` |
| two files 4033 landed, none recorded | red at both; `tessr adopt text --plan` refuses both: nobody holds 4033 |
| `x` landed and adopted, then another 4033 by `git pull` and `git push` | red at the second alone; `tessr brief RFC-4033` is still `x` |
| the same, `x` then deleted | still taken; but `next: tessr relink RFC-4033 text/4033-other.md` |

The last two rows are design 4's core, done by hand: **once a row exists, the order of history no longer matters.**

## Four designs
All share `numbers_from`, the refused mint and the rename of `0000`:
```toml
[registries.rfcs]
prefix = "RFC"
title = "Rust RFCs"
numbers_from = "the pull request that adds the document"
[registries.rfcs.storage]
kind = "directory"
path = "text"
file_name = "{n:04}-{title}.md"
candidates = "named"
```
1. **The Ledger before the merge, by a maintainer** (rust-rfcs). The pull request is red until someone who may push runs
   `gh pr checkout 4033 && tessr adopt text/4033-x.md` and starts its job again.
2. **A robot reserves at the opening** (ember-rfcs). A `pull_request_target` job runs a new `tessr reserve`.
3. **The landing holds the number, read from history** (rust-rfcs). The first form of this piece.
4. **The Ledger just after the merge** (rust-rfcs). The pull request passes with a notice. A maintainer's
   `tessr sync` records the number. Until then the document is *unrecorded*: it holds nothing.

| | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Who holds a number | the Ledger | the Ledger | the history, then the Ledger | **the Ledger** |
| Act for each document | one, before the merge, by a person | none | none | one `tessr sync` after the merge, for all that landed since the last |
| Contributor's pull request | red until that act | green after a minute | green | green |
| Credential | a person's | writes, in a job strangers start | none | a person's |
| When a number is unprotected | never once merged | never once opened | until a recording nobody has to make | from the landing to its recording, in three cases |
| A changed order, folder or template | harmless | harmless | **changes the holder** | harmless once recorded; seen before |
| Who can spend a number | who may push | anyone who opens a pull request | who may merge | who may merge |
| Rulings | none | against ADR-14 | `RUL-3`, `RUL-13` | `RUL-13`, a sentence in `RUL-199` |

### What each blocking point becomes
| | Design 1 | Design 3 | Design 4 |
|---|---|---|---|
| B1 a row landed then deleted | none | open | rows are left out; a deleted file is seen since the last recording |
| B2 `git pull` and `git push` reorder two landings | none | the holder changes | **gone** once recorded (V). In the window, both files are red and neither is granted |
| B3 folder, template, `exclude` or key changes | none | the number is free | **gone** once recorded. Before, the landing is read under its own commit's configuration, and is still due |
| B4 a new file at the old path of a moved document | as on main | the holder changes with the recording | **gone**: the place the Default branch binds comes first |
| B5 the second document renamed, still citing the old id | the same | the same | **the same**: the refusal lists the lines; nothing sees them once the file is renamed |
| B6 another repository cites the document | none | cannot be judged | **gone**: it reads the Ledger, and is refused until the row exists |
| B7 `retire` of a wrong number | `--force` | `--force` | `--force`, once recorded |
| B8 a document lands before the Ledger exists | exit 2 | exit 2 | **gone**: no evidence of a lost Ledger is read from such a Registry |

## The choice
**Design 4.** Its holder is always the Ledger's, and what it has not recorded yet is seen, but for the three cases of the first
lines. It asks nothing of the contributor. Of the maintainer it asks one command, after the merge, for as many documents
as have landed. Design 1 is stronger by that window alone. It asks for a checkout of each contributor's branch and an act
before each merge, and most of rust-rfcs' merges come from forks (247 of 290). Design 1 is what remains if the owner keeps
`RUL-13` as it is. The read since the last recording costs `check` 0.1 s for 100 commits, on rust-rfcs and k8s-keps (V).

### The way, from the merge to the green Default branch
| Who, where | Does | Sees |
|---|---|---|
| maintainer, on the host | merges pull request 4033 | the pull request was green, with a notice |
| the host | runs the check on `main` | red: `E-ENTRY-UNRECORDED: text/4033-x.md …`, `next: tessr sync` |
| maintainer, in any clone that does not draft | `tessr sync` | `recorded RFC-4033	text/4033-x.md` |
| maintainer, on the host | starts the failed check again, or leaves it to the next landing | `✓ 0 findings`, at the same commit |

The recording is a push to the Ledger's ref and no commit, so nothing starts the check by itself.

### When the maintainer forgets for a day
Three documents landed. Every one is still known, and one `tessr sync` records all three.

| Who | What he sees that day |
|---|---|
| the maintainer | `main` is red since the first landing, one finding for each document, each with `next: tessr sync`. A real defect that lands that day is one more finding in a check already red: **he can miss it** |
| the next contributor, at a free number | green, with a notice for his document and one for each that waits |
| a contributor who states a number that landed that day | refused, `E-ENTRY-TAKEN`, as on any day |
| a contributor who deletes, renames or replaces one of the three | refused: `wait until main records it …`. He can do nothing but wait |
| a contributor who cites one of the three | green |
| another repository that cites one of the three | refused until the recording |
| a fork that updated its `main` | the same red there, if it runs the check. `tessr sync` on the fork writes the fork's own Ledger and changes nothing upstream |
| nobody | the three cases of the first lines. Each needs a push that no check judged, or a stacked pull request merged on an old green. A `main` that takes only checked pull requests and no forced push leaves the last alone (I) |

### Not now: a job that records at each landing
A workflow on the push to `main`, with `contents: write`, would run a command that records the pushed commit. The window would
last a minute, and the first of two quick landings would get the number with nobody to ask. **Its risk:**
- `RUL-209.5` rejects "a new privileged path that writes the Ledger with no review at that moment". This is one.
- Its token could also push to any branch that no rule protects. Our own validator holds more, an App's key, but only
  behind an owner's approval.
- **Unproved**: that a host lets a run's own token push `refs/tessera/alloc/<key>` (I). If not, it costs a secret.
- A push made with such a token starts no job (I), and a run can fail: somebody still has to look.
- It needs a command that records no ending, which `tessr sync` does.

### What `check` says between the landing and the recording
| Tree | Answer |
|---|---|
| the Default branch's own commit | exit 1, `E-ENTRY-UNRECORDED: text/4033-x.md: the document landed and no ledger row grants it RFC-4033 …`, `next: tessr sync` |
| any other pull request or branch | exit 0, `notice[given]`: nobody is stopped by another author's landing |
| a branch that deletes, renames or replaces it, or changes its folder, template, `exclude` or key | exit 1, `E-ENTRY-UNRECORDED` |
| the Default branch, once the document was deleted or hidden there | exit 1, `E-ENTRY-UNRECORDED`, naming both commits |
| a branch that adds another 4033 | exit 1, `E-ENTRY-TAKEN` |
| another repository that cites it | exit 1, `E-CITE-UNKNOWN`: not recorded yet |

## The stories
**1. Rust, from a fork.** The author opens the pull request with `text/0000-x.md`: CI answers `E-FORM-NAME … next: rename it
to the number it was given: git mv text/0000-x.md text/<number>-x.md`. GitHub gives 4033, the author renames. CI: exit 0,
`notice[given]: text/4033-x.md states RFC-4033, which no document holds at main 4cfa7908392d; it is granted once it
lands`. The maintainer merges on GitHub. He runs `tessr sync`, as told above. rust-rfcs once
merged `0000-` files and renamed them after; the check now refuses that merge.

**2. Two pull requests, one number.** Both green while open: **nobody sees it**, and nobody holds it. The first lands and
is recorded. The second is red at its next check: `E-ENTRY-TAKEN … RFC-4033 is text/4033-x.md; this change cites RFC-4033
at text/4033-other.md:3`. Merged on its old green, `main` is red at the second file for everyone, and the id is still the
first's. A merge queue removes that case.

**3. A coin type chosen by an applicant.** Not here: table rows belong to `row-number`. The key is refused on a File
registry. What this piece leaves it: the grant after the landing, and the rule that an unrecorded document is not
dropped. multicodec, CSV and hexadecimal, is served by neither.

**4. A maintainer types `tessr mint rfcs "My awesome feature"`.** Exit 1, nothing written, nothing fetched:
```
tessr: error[E-MINT-GIVEN]: rfcs: a document of this registry takes its number from the pull request that adds the document, so tessr grants none; expected a document written under the number it was given, found a mint.
  next: write it as text/<number>-my-awesome-feature.md, <number> being the one it was given, and commit it
```

**5. Document A cites a proposal still open elsewhere.** Refused, `next: if its document has not landed, cite it once it has,
and write the id in backticks until then; else correct the id`. In one pull request with it, it passes. 47 places in
k8s-keps and 2 in rust-rfcs go to debt. Citing it by its URL is the piece `address-citation`.

**6. Blocks by category.** The author picks the next number of the block, `SA1147.md`: green, recorded once landed; a taken
number is refused. `tessr` does not know the blocks. Two projects of thirty want that; it is left out.

## Who can give a number twice
| Step | Who could | Seen when, by whom |
|---|---|---|
| issuing | an editor; two trackers, as in ember-rfcs | when two files state it |
| two open pull requests | any two authors | not until one lands; no id names either yet |
| landing the second | a maintainer, on a stale green | at once, by the check of `main`; the first keeps it |
| **the window**: one of the three cases | who may push to `main` | **not seen** |
| **the window**: two land, a person keeps the second | that person | red before he chooses; what cited the first is **not listed** |
| replacing a file under the same path | any author, or a bad answer to git's `add/add` conflict | **not seen**, as today. It matters where a name is the number alone |
| a `relink` to another document | its author | by the reviewer, in `.tessera/moves` |
| a refused document renamed, its own old id left in it | its author | listed by the refusal, **not seen** after |
| moving the Horizon | the owner | by design, `RUL-159` |
| a fork | nobody: its Ledger binds only itself | — |

**The three judged defects**, in such a Registry only: 1 loses its cause, since no row is pending, and rows from before the
key are criterion 8's; 2 becomes a question that a person can still answer wrongly; 7 cannot happen, since a fork cannot
mint and what it records is judged again upstream. A Registry that counts still needs its own repairs.

## What is wrong if the choice is wrong
- If maintainers tire of a red `main` after each landing, they switch the check off, and lose the refusals with it.
- If a project merges many documents a day, the command is one more chore, and the job's question comes back.

## Rulings and sentences to change
| Where | Old | New |
|---|---|---|
| `RUL-13` | "A file added without an id may exist while drafting and is refused at commit." | the same, then: "A Registry that takes its numbers from elsewhere admits a file whose name states a number that no Ledger row and no other document has; the Ledger grants it that number once it has landed." |
| `RUL-199.5` | "The drafts keep the template that numbers the folder's other files and exclude that file, and its refusal names an action that works." | the same, then: "In a Registry that takes its numbers from elsewhere, such a file may wait on a branch for its number, and no commit tree admits it." |

- **`RUL-3` stands**: every number is still allocated by a push to a ref outside every branch. So do `RUL-12`, `RUL-14`,
  `RUL-159`, `RUL-186`, `RUL-189` and `RUL-209`.
- **Records**: `ADR-1.2` (the schema absorbs the key), `ADR-2.2` (no evidence of a lost Ledger from such a Registry), `ADR-5.2`
  (unregistered files; a pending Entry's relink; the file of a retired Entry, moved to a free number; where a followed
  Entry is bound), `ADR-26` and `ADR-34.2.9` (what `tessr sync` records). `ADR-9.2`, `ADR-14` and `ADR-33.2.4` do not change.
- **Criteria**: `AC-2` (one more notice). `AC-460` and `AC-515` stand, for registries that count.
- **Guides**: `UG-2.1`, `UG-10.2`, `UG-11` (the red after a landing, the merge queue), `UG-15.3` and `UGD-15` (the key; `counter_start` no longer
  always required), `UG-17.2`, `UGD-11`, and `UGD-20` (`E-MINT-GIVEN`, `E-ENTRY-TAKEN`, `E-ENTRY-UNRECORDED`).

## What the prototype must prove
1. Criteria 4 to 7 and 15 to 18 on the toy fixture. If 17 fails, the window is wider than said.
2. The way above, once, on a hosted throwaway repository: red after the merge, green when started again.
3. The replays of rust-rfcs, ember-rfcs, go-proposals, stylecop and slips with the key, recording after each landing: the 12
   refusals fall to 0, and no other finding changes. k8s-keps (`sig-node`) and ms-terminal by hand.
4. The second files of the table above, played on ember-rfcs: each is refused, and the first keeps its number.
5. For the judge: `check` and `mint` with and without the key on rust-rfcs, and cosmos-sdk and govuk-aws unchanged.

## Left out
Table rows. Asking GitHub whether 4033 is this pull request. Blocks. Hexadecimal. `mint --number`. A Registry that does
both. Reserved numbers with no document, which stay debt. Need 10 in a Registry that counts, where a contributor drafts.
Where every branch drafts by policy, the validations record.
