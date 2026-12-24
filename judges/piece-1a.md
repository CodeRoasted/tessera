# Judge 1: the nine repairs (epic/numbers--repairs-nine, 7dbd987b)

Base for comparison: 34bdd7d8, the origin/main merged into the branch (origin/main has since moved to 0e2b4969; `git merge-tree` finds no conflict).
Every trial ran in throwaway repositories with a local bare remote. Evidence tests: commit a4412fd5 (tests only).

## Verdict on the whole

Land with a listed follow-up, but not as it stands. Every repair improves on origin/main and none has to be undone. Before the merge:

1. A1 is incomplete. A clear or a purge still deletes a ledger that the remote's default branch declares, exit 0, in three cases (section 1 and 3). A prototype of 35 added lines closes them (`judge-1-prototype.diff`); a builder must do it properly.
2. The branch brings 4 red tests of its own (findings 6 and 26, not asked for), and my commit adds 5 red ones for item 1. Merged now, the suite is red.
3. `REPORT.md` stands at the repository root and would land.

## Verdict per repair

| Repair | Verdict | Fault planted: does a test go red? |
|---|---|---|
| A1 live ledgers | **refused as complete**: three counterexamples. Severity high, frequency low | With the read alone or the lease alone removed, the author's 11 tests pass; with both removed, 3 fail. My tests now hold each half |
| A2 numbers seen | accepted | yes (1). The "ledger deleted by hand" half had no test; added |
| A3 plan of what is lost | accepted, one omission and one wrong wording (minor) | yes, rows (1) and names (1) |
| A4 withdrawn names | accepted | history: yes (2). `declared_at` reading a commit by its own configuration: **no test goes red** |
| A5 unrelated name | accepted | yes, own (1) and scope (1) |
| A21 drafts counted | accepted | tree: yes (3). The drafts of the same group of requests: **no test goes red** |
| B23/B27 unread row | accepted | yes (7) |
| B35 taken key | accepted | yes (2). The reset half had no test; added |
| B26 retired successor | accepted | yes (4) |

## 1. The race

**The window.** The lease is compared by the client with what the remote advertised when the connection opened. `GIT_TRACE_PACKET` shows that the only command sent is the ledger's deletion; nothing about `main` reaches the server. The window runs from that advertisement to the server's update.

**It is wider than the report says.** Its section 4 calls it "an instant", "one connection". git runs the user's `pre-push` hook inside it, and tessr's push does not skip hooks. A team whose hook runs its tests has a window as long as those tests.

**Reproduced with the real tessr**, no git wrapper: a `pre-push` hook during which a colleague pushes the revert.

    tessr setup clear --confirm team --digest ...   -> exit 0, "deleted":["refs/tessera/alloc/adr"]
    remote after: refs/tessera/cleared only; main holds .tessera/registries.toml

The purge does the same. Tests: `test_a_configuration_landed_while_git_pushes_keeps_its_ledger[clear|purge]`, red.

**What the user loses.** Retirements and successors: DEC-1, retired by DEC-2, reads `removed`, with no successor, after the colleague's `tessr init`. For the clear, no number is granted twice: the new ledger starts at counter 3 from the witness, and the next mint gave DEC-4. Nothing warns anyone: `check` prints 0 findings.

**Recovery.** The witness records each ref's name and head, not its objects, and has no parent that keeps them. While a clone or the remote still holds the commit:
- no new ledger yet: the first push of the printed undo line puts it back (verified). The line then exits 1, because `main` already holds the revert;
- a new ledger already created: the undo line is refused, and `tessr ledger reset adr --include <head>` brings back DEC-1 and its successor (verified).
Once every copy is collected, the rows are gone.

**Do the records promise more?** Yes. ADR-13.2: "If the configuration lands again first, no Ledger was deleted, and nothing is left to put back." The docstrings of `unmoved` and `_remote_part` ("lands only while the default branch stands where the plan read it") say the same.

**Can it be closed?** Yes, cheaply, though not by the push itself. After the push, read the branch again; if it moved, push the deleted refs back, created only where none arrived, and refuse `E-CLEAR-MOVED`. A landing after that read is a landing after the clear. The prototype makes one extra `ls-remote`; adding the branch to the existing read-back would make none. What stays open: the process dying between the two pushes, or a new ledger created in between, which the refusal can name.

**Local mode** has the same race, and there it can be closed exactly: `verify refs/heads/<branch> <commit>` in the `update-ref` transaction. Red test: `test_a_configuration_committed_before_a_local_mode_clears_transaction_keeps_its_ledger` (it needs a git wrapper).

With the prototype, all 9 tests of `test_clear_purge_landings.py` pass. The older suites were not run on it.

## 2. Stale clones

`main` in three states (declares adr, no longer does, declares it again):

| Clone | Clear | Purge |
|---|---|---|
| fresh, behind on the branch, on the ledgers, on both, single-branch | right in all three | right in all three |
| no configuration in the tree | right in all three | refused `E-CONFIG-SOURCE` in all three |
| shallow (depth 1) | right, except after the removal: "nothing to clear" while the ledgers stand | right in all three |
| offline | refused `E-ALLOC-REMOTE`; not run for "no longer declares" (my fixture failed there) | refused; not run for "no longer declares" |

- High-water mark missing or older: the ledger's counter is recorded. Counter newer (9) or another head (7): 9 and 7 are recorded, by clear and purge. Unreadable: `E-ALLOC-MARK`.
- Reset, 7 kinds of clone: judged on the remote's ledger, nothing written. All of these plans were "nothing to reset", so no reset was applied from a stale clone. A reset still judges "declared" by the clone's own view, as the report says.
- Three clears at once: one lands; one is refused `E-CLEAR-MOVED`; one says `E-ALLOC-REMOTE ... did not complete as one transaction: ... landed`, which is false: the other clear landed whole. State right. Two purges and a mint at once: same false message, state right, the mint refused. `_lost` is unchanged by this branch.
- The shallow clone's "nothing to clear" loses nothing but misleads. Not run on the base; the reading that causes it is unchanged.

## 3. Renamed default branch

- **Old branch deleted:** refused `E-CONFIG-SOURCE`; its `next:` runs and the second plan is right. Accepted.
- **Old branch kept:** the clone records `main`, the remote's HEAD names `trunk`, and `trunk` declares adr. Clear and purge both **delete the live ledger, exit 0**, with no race. The report lists this as open. ADR-1.2 already makes convergence ask the remote for its HEAD before it writes a ledger; a deletion deserves no less. `ls-remote --symref <remote> HEAD <branch>` answers it in the call already made. Red: `test_a_renamed_default_branch_keeps_the_ledgers_it_declares[clear|purge]`.

## 4. Successor cycles

- Drafted in one tree, 2 or 3 entries, or on two merged branches: `retire` accepts each, then `check` (working tree, staged, HEAD) refuses the closing line, `E-DRAFT-CONFLICT`. Landed past the hook, `sync` records the others and leaves that line: **the Ledger never holds a cycle**, but `check` stays red until the line is edited.
- With `--now`: the closing act is refused `E-RETIRE-BY`.
- Severity low. The message says "the Ledger contradicts this drafted act" when another draft does.
- Not run: the same in a tree with `drafting` on. `draft start` refuses on the default branch, where my trial stood.

## 5. False refusals, and plans against acts

- **Any landing voids a clear's or purge's plan.** An unrelated README commit between plan and confirm: refused `E-CLEAR-MOVED` / `E-PURGE-MOVED` here, accepted on the base (both run). On a busy default branch a person may have to plan several times. Medium-low. It follows from "the plan confirmed is the plan applied"; the owner may prefer to compare the configuration rather than the commit.
- **B23**: 45 titles in 3 file registries and 30 file shapes, both builds. Newly refused: `<T>` (text-key table and heading), `<br>`, `#`, `##` (heading), and a file ending in an open `<?php`. Each leaves a row with no title or no row: right.
- **B26**: a chain (DEC-1 by DEC-2 landed, then DEC-2 by DEC-3) and a successor restored since are still accepted.
- **A3, omission**: a name minted and never landed (WORD-6) is not listed as pending, though DEC-5 in the same state is. ADR-13.2 says "each row the Ledger granted whose number no commit ... states". Its number stays taken.
- **A3, wording**: `WORD-1 retired, its name "Gate" can be granted again` where only the name is retired; WORD-1 is active as "Portal".
- The other lines matched the ledgers' contents in a fixture with retired entries, names, aliases and a withdrawn registry. The purge's plan matched its act in the runs above.

## 6. Older tests

`tests/recovery`, `tests/registries` and the 23 files elsewhere that name what changed, `-m "not slow"`: **4 failed, 2241 passed, 7 skipped, 2 xfailed** (85 min on a shared machine). The 4 are in files this branch adds, and fail on the base too: 3 in `test_names_withdrawn.py`, 1 in `test_naming_successor.py`. No older test fails, so I stopped the whole run on the base and ran only those two files there (8 failed, 4 passed).
`tcheck` of 7dbd987b: 0 findings. Two wheel tests of `test_layout.py` fail here because the venv has no pip.

## 7. Cost

This repository's history and ledgers in a throwaway clone, one run each, shared machine: times are indicative, git calls are exact.

| Command | Base | Here |
|---|---|---|
| `check --tree HEAD`, cold | 62.7 s, 648 calls | 58.3 s, 648 calls |
| `check --tree HEAD`, warm | 7.5 s, 39 | 5.2 s, 39 |
| `mint adr --plan` | 0.80 s, 21 | 0.74 s, 21 |
| `mint` (drafted), adr / rulings | 0.43 / 0.50 s, 10 | 0.52 / 0.43 s, 10 |
| `clear --plan`, first run | 0.45 s, 15 (1 network) | 0.47 s, 18 (2) |
| `clear --plan`, second run, cold | 0.88 s, 41 (1) | 0.79 s, 47 (2) |
| `ledger purge --plan`, warm | 0.52 s, 10 (2) | 0.46 s, 12 (3) |

One more network call for clear and purge; nothing measurable elsewhere. A mint that grants on the remote was not timed; its plan was.

## 8. Texts

Made or left false by this change:
- UGD-20 row `E-CLEAR-MOVED` and its `tessr explain` text: "a digest other than the recomputed plan's". It is also refused when the default branch, or a ref, moved before the push.
- UGD-20 row `E-CONFIG-SOURCE`: does not name a recorded branch the *remote* no longer holds.
- ADR-13.2's sentence quoted in section 1, until the window is closed.

False before this change, seen on the way:
- UC-7.6 and UG-18.6: a clear "plans the removal of the team's ledgers too". Since AC-462 the first run only lists them as waiting.
- UC-7.10: a number whose file never landed "may be given again". Since AC-461 it stays taken.

Every `next:` met in these trials that I ran, ran. I did not run each one the change touches.

## Not covered

Windows, macOS, tests marked slow, a hosted remote (GitHub), HTTP transport. That the renamed-branch and Local-mode losses exist on the base is inferred from its code, not run.

---

# Judge 1, second round: the fresh builder's work (17445897, then 8df4ae8d)

**It may land once one sentence is added to UG-18.1 and ADR-13.2 (below). No code change is asked for.**

## The one refutation: an older line gives a number twice

ADR-13.2 says the printed line is "run as it is". After a later purge or clear of the same prefix its `--floor` is too low, and the plan ends on a push that gives a number twice, with no refusal. Run as printed:
- purge at counter 3, put back, DEC-4 minted, purge again (floor 4), then the FIRST line: `mint` gives **DEC-4 again**. The same with two clears (the witness holds 4);
- builder's doubt 3: A purges a remote rewound to 3; B, whose mark is 5, raises the floor to 5, which prints no line; A's line, the only one there is, holds `--floor 3`: a fresh clone's `mint` gives **DEC-4 again**.

"Use the latest line" is therefore not enough. Smallest change, words only, in UG-18.1 after "Run the line the command printed for it", and the same in ADR-13.2, *How it comes back* (UC-6.31 can point there):

> If another purge or clear came after that line was printed, its counter can be too low, and a number would be given twice: after `--floor`, write the counter that your remote keeps now, where it is higher.

The commands that print that counter are already in UG-18.1. The full cure, a reset that reads the floor and the witness itself, belongs with the branch the put-back waits on.

## The seven points

1. Local mode: accepted, clear and purge. The `verify` line removed from the purge: its test goes red. (Clear: seen in the diff and its test passes; that half not planted.)
2. A clear with a digest once the registries are declared again: E-CLEAR-MOVED. Rule removed: red.
3. Names: both lines as the contract says; read from the diff and its test.
4. The way back, run as printed. Right: sound and rewound remote, Horizon-freed floor, unnumbered document, text-keyed file, new Ledger started, the latest line after two clears or two purges, and the Global registry (no test holds that one: same head back, "Gate" still refused E-NAME-TAKEN, next number new). Wrong: only the older line above. Where a new Ledger started, or the head is below the counter, documents with no number in their file are released; the plan lists them and UG-18.1 and ADR-13.2 say so.
   - Also released, from a clone that never fetched since a Horizon freed its mark: its stale mark (5) gives `--floor 5` for a sound head at 2. Listed in the plan. Rare, no number twice; ADR's "One that the Horizon freed is left out" is not true of a mark.
5. `reset --include --floor` with no Ledger: releases nothing. Planted out: 6 cases red.
6. Digest: my test, 34d4d7ff, red for both when the line enters the digest. On one repository, 7dbd987b and 8df4ae8d, twice each: clear c26597228f35996e, purge 11702e11b5d8819f, unchanged.
7. Closed: A3's two faults; the two halves no test held (planted again: 4 and 1 cases red); the texts I listed.

The remote-mode limit is stated truly in ADR-13.2 and UG-18.1: the `pre-push` hook, exit 0, how it is seen, how it comes back.

## The builder's five doubts

1. Confirming the first run twice: exit 1, nothing written, and its `next:` prints "nothing to clear until...". Accept: the contract wants it, and the harm is one more command.
2. Accept. The higher floor protects numbers another purge holds; the plan lists what it releases.
3. Yes, a number twice: the refutation above.
4. Accept: nothing was granted, nothing to bring back.
5. Confirmed by reading `merged_counters`: the old counter is kept and stamped with the new commit, so freed numbers are taken again. Numbers skipped, none given twice. Older than this work; follow-up.

## Runs

On 8df4ae8d: test_reset_way_back (23), test_clear_purge_landings (10), the digest test (2) and 10 of 12 of test_clear_live_ledgers pass; the last two were cut off by the 10-minute limit. Faults were planted at 17445897, five at once. The whole suite was not run here.
