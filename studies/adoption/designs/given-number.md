# `given-number`: numbers that come from elsewhere, and authors who cannot push

**The chosen design, 4, weakens the promise in one window.** A document states the number it was given and its pull request
passes. After the merge a maintainer runs `tessr sync`, and the Ledger grants the number. A landing not recorded yet is
seen from the commits since the last recording, even deleted or hidden by a new configuration. **Four things are not seen
before the recording**: a forced push that drops the landing; a deletion that a `git pull` and `git push` then hides; a move,
unchanged, to another number; and, until the first `tessr sync` after the key landed, a change that drops the key again,
which green pull requests alone can bring. After one of them, a second document can take the number. The window lasts until somebody
runs `tessr sync`, and the Default branch's check is red all that time. Design 1 has no window, at the price of an act
before each merge.

**The owner answered on the job that would record by itself: not now** (2026-12-23). It is an alternative here, with its risk.
Nothing in the contract builds it or needs it.

Contract: `docs/adr/ADR-draft-a47165-1.md` and 20 criteria, `AC-draft-a47165-2` to `AC-draft-a47165-21`, named below by
their last number. `given-number-answers.md` answers the reviews, the tester and the judge. **V**: a command showed it. **I**: inferred. What a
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
| When a number is unprotected | never once merged | never once opened | until a recording nobody has to make | from the landing to its recording, in four cases |
| A changed order, folder or template | harmless | harmless | **changes the holder** | harmless once recorded; seen before |
| Who can spend a number | who may push | anyone who opens a pull request | who may merge | who may merge |
| Rulings | none | against ADR-14 | `RUL-3`, `RUL-13` | `RUL-13`, a sentence in `RUL-199` |

## The choice
**Design 4.** Its holder is always the Ledger's, and what it has not recorded yet is seen, but for the four cases of the first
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
| another repository that cites one of the three | refused until the recording |
| a fork that updated its `main` | the same red there, if it runs the check. `tessr sync` on the fork writes the fork's own Ledger and changes nothing upstream |
| nobody | the four cases of the first lines. A `main` that takes only checked pull requests and no forced push leaves the last two (I) |

### Not now: a job that records at each landing
A workflow on the push to `main`, with `contents: write`, would run a command that records the pushed commit. The window would
last a minute, and the first of two quick landings would get the number with nobody to ask. **Its risk:**
- `RUL-209.5` rejects "a new privileged path that writes the Ledger with no review at that moment". This is one.
- Its token could also push to any branch that no rule protects. Our own validator holds more, an App's key, but only
  behind an owner's approval.
- **Unproved**: that a host lets a run's own token push `refs/tessera/alloc/<key>` (I). If not, it costs a secret.
- A run can fail, so somebody still has to look, and it needs a command that records no ending, which `tessr sync` does.

### What `check` says between the landing and the recording
| Tree | Answer |
|---|---|
| the Default branch's own commit | exit 1, `E-ENTRY-UNRECORDED: text/4033-x.md: the document landed and no ledger row grants it RFC-4033 …`, `next: tessr sync` |
| any other pull request or branch | exit 0, `notice[given]`: nobody is stopped by another author's landing |
| a branch that deletes, renames or replaces it, or changes its folder, template, `exclude` or key | exit 1, `E-ENTRY-UNRECORDED` |
| the Default branch, once the document was deleted or hidden there | exit 1, `E-ENTRY-UNRECORDED`, naming both commits |
| a branch that adds another 4033 | exit 1, `E-ENTRY-TAKEN` |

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
| landing the second | a maintainer, on a stale green | at once, by the check of `main`; the first keeps it |
| **the window**: one of the four cases | who may push to `main` | **not seen** |
| **the window**: two land, a person keeps the second | that person | red before he chooses; what cited the first is **not listed** |
| replacing a file under the same path | any author, or a bad answer to git's `add/add` conflict | **not seen**, as today. It matters where a name is the number alone |
| a `relink` to another document | its author | by the reviewer, in `.tessera/moves` |
| a refused document renamed, its own old id left in it | its author | listed by the refusal, **not seen** after |
| moving the Horizon | the owner | by design, `RUL-159` |

**The three judged defects**, in such a Registry only: 1 loses its cause, since no row is pending, and rows from before the
key are criterion 8's; 2 becomes a question that a person can still answer wrongly; 7 cannot happen, since a fork cannot
mint and what it records is judged again upstream. A Registry that counts still needs its own repairs.

## What is wrong if the choice is wrong
- If maintainers tire of a red `main` after each landing, they switch the check off, and lose the refusals with it.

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

## For who lands it
**The judge refused the prototype** (code `758cabd9`); the design holds: no number went twice into a Ledger, and no row moved.
Nothing was built after it. The code still does otherwise than the contract:

| The judge's case | The contract | Criterion |
|---|---|---|
| 1, 2: a document that the key's commit renames is never due, or its rival gets the number | the commit that declares the key lands all it brings | 19 |
| 3: the key dropped before the first recording | the first `tessr sync` writes R, `main` red until then; before it, admitted above | 19, 17 |
| 4: R under a schema no longer read | the first readable configuration after it | 20 |
| 5: R that the tip does not descend from | set aside, in every clone | 20 |
| 6: two people settle one number, both told yes | the loser is refused | 7 |
| 7: a counting Registry granted a number | nothing lands while the key is dropped | 19 |
| `main` silent after a document lands at a retired path | red until restored or renamed | 18 |
| the refused push says `mint with --provisional` (`registries/allocator.py`) | `next:` names `tessr sync`; exit 2 stands | 15 |

- **The first R also ends the cost he measured**: at 1,500 documents, 1.7 to 2.4 s of processor for each warm check, against 0.8
  to 1.1 s once something is recorded. A repository that adds the key pays it until its first `tessr sync`.
- **Faults he planted that no test catches**, each now in a criterion and still without a test: a second number for a recorded
  document, a contest forgotten, a line R not carried, a floor ignored, a returned file read as another (21); a shallow
  history read as whole (20); the walk begun at the newest change (19); a row overwritten, a loss unsaid by `--changed` (7).
- **Tests to repair**: C12 reads `entries` for a successor kept in `superseded`; C15 leaves `.tessera/moves` behind, and wants exit
  1 where 2 is right.
- **It conflicts with main** in `src/tessr/engine/service.py` alone (V, `git merge-tree`, 2026-12-24). Main has changed `sync` and the
  validation's plan since: read that change before merging, not only the conflict.
- **Never done**: a real host; stylecop's replay; k8s-keps and ms-terminal by hand; the guides, records and rulings above.

## Left out
Table rows. Asking GitHub whether 4033 is this pull request. Blocks. Hexadecimal. `mint --number`. A Registry that does
both. Reserved numbers with no document, which stay debt. Need 10 in a Registry that counts, where a contributor drafts.
Where every branch drafts by policy, the validations record.
