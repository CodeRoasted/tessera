# Judge 6: the build of the older audits' contract

Judged at 6af0e69e, then the tip 953ba2a4 for items 2 and 4 and for the planted faults. Every trial is the real `tessr` in throwaway repositories with local bare remotes. (Verdict of item 1 first; the rest follows.)

## Item 1, c3b1df26: ACCEPTED, may land

What the contract asks (AC-draft-63bdd2-1) holds for the purge, both runs of the clear and the reset. Tried: HEAD changed between plan and apply; detached HEAD on the remote; HEAD naming no branch; protocol v0, v1 and v2; plain HTTP with no git server; a remote holding `refs/remotes/origin/HEAD`; single-branch and depth-1 clones; branches `release/été` and `a/refs/heads/main`. Each printed `next:` I ran, ran, and the second plan was right. No false refusal found, beyond those AC-272 already gives convergence (a remote with a detached HEAD).

Three things it does not close; none is made by it:

1. **(Handed off as epic/numbers--reset.) A reset still judges by the clone's last fetch of the same branch. SEVERE for a user, one command away.** `_default_tip` reads the remote's commit and `reset` throws it away. The team changes prefix DEC to REC, moves the two files, `tessr sync`, `check` 0 findings. A clone that has not fetched since: `tessr ledger reset adr --plan` lists DEC-1 and DEC-2 `unnumbered`, its apply exits 0, and both live numbers are released for good; the team's `check` then has 2 findings that tell them to rename both files. A fresh clone's plan of the same ledger says `kept 2`, `nothing to reset`. A raised `counter_start` is missed the same way (floor 1 instead of 99). It is the loss ADR-13.2 now gives as its reason, without any renamed branch. The purge and the clear are safe: they read `_default_now`.
2. **The window between the apply's answer and its push.** Measured 1.1 s with a git shim that adds about 50 ms to each of 14 calls; in it HEAD can change, and the purge, the clear and the reset land. A `pre-push` hook runs inside it, so a hook that takes minutes makes it minutes: shown with a hook that changes HEAD. The code's comment and the commit say so; **the contract does not**. One sentence in ADR-13.2 is owed.
3. **`remote.origin.pushurl` naming another server than `url`** (fetch from a mirror, push to the primary): HEAD is asked of the mirror. The purge deleted the primary's live ledger, then said `nothing landed`, since it reads back from the mirror. Rare; older than this branch.

Planted faults, all seen red: no question in the reset (4 tests), none in its apply (2), no comparison of names (10), a question in Local mode (1).

## Item 2, e77e9ea2, 3d80cb49, 953ba2a4: REFUSED, it doubles numbers

1. **The reset that the refusal names, run in a clone that never saw the Ledger, grants numbers twice. SEVERE.** WORD-1 "Gate" and WORD-2 "Lamp" landed; `adr`'s Ledger is pushed to the ref of `lexicon`. A fresh clone is refused, `next: tessr ledger reset lexicon --plan`. That plan: `floor 0 (set by counter_start)`, `kept 0`, `released 0`, no warning. Applied, `tessr mint lexicon "Later"` prints **WORD-1**. With `notes`: NOTE-2 granted and not landed, the fresh clone's floor is 1, and it grants NOTE-2 again; the first clone's next reset then says `kept 2: NOTE-1, NOTE-2` for two documents. NOTE-1, landed, loses its row and must be adopted again.
   Before e77e9ea2 the reset was refused there (`E-RESET-INCLUDE`, by the code and the contract's text). A head that is no Ledger at all already did this for `notes` (run at 6af0e69e; unchanged by this item).
   Recommendation: where the remote's head gives no row, no other parent or reset ref does, and this clone holds no mark, the plan refuses: run it in a clone that saw the Ledger, or give `--floor`. The contract needs that clause.
2. **953ba2a4 makes a fresh clone stop in the sound `adr`, and tells it to retire live decisions.** `notes` withdrawn, its ref holding `adr`'s Ledger: `tessr mint adr` exits 1 with `E-CONVERGE-REMOVED`, `found DEC-1 ... DEC-5 active`, `next: ... tessr retire DEC-1 --force`, which exits 0 and drafts it. At 6af0e69e the mint gives DEC-6. The tests branch did the same, so main loses nothing by it, but it contradicts ADR-34.2.5 ("No reader takes anything, a row"). `test_undeclared_ledger_past_initial_value_still_refused` asks for that code. Recommendation: keep a refusal, name the wrong ref, and change that test. The way out that works: declare `notes` again, then its reset (run: NOTE-1 kept, DEC-6 minted).
3. Low: for an undeclared key, `ledger purge notes --plan` names `ledger reset notes --plan`, which is refused as unknown.

**Does skipping foreign commits itself lower a counter, lose a row or free a number?** In the clone that saw the Ledger, no case found: two refs swapped, Local mode, a retired row, the counters 5 against 1. Each reset kept every row, the next numbers were right, `check` 0 findings.
In a fresh clone, before the reset, only `mint adr` goes on, as the criterion says; `sync`, `check`, `retire DEC-2 --now` and `mint lexicon` are refused for `notes`. The criterion's title, "stops that Registry alone", promises more.

Faults: foreign counter counted (4 red), foreign prefixes read (2 red). **Not caught by any test of the branch:** `own_commits` filtering nothing (11 passed), so the "no reason" test proves nothing; my `test_reset_wrong_ref_history.py` goes red (2). Also uncaught: `own_chain` stopping at the foreign parent, a fetch marking a foreign head, a reset reading a foreign mark, a clear counting a foreign head.

## Item 3, 3f39ed65 + dc0e3d0d: ACCEPTED, may land

One fetch per check, whether one line or three are above the view, 0 once the view holds them; a number never allocated costs one fetch at every check, as a citation does. The hook fetches once and commits; offline it refuses with `tessr system fetch && tessr check --fetched`, which ends the matter. `sync --plan`, `brief` and a drafting tree agree. Faults seen red: no fetch (5), always "never allocated" (7), Local mode (3).

## Item 4, 4356f549: REFUSED until one line changes; 5d073cd7 and 6af0e69e accepted

`tessr ledger reset lexicon --floor 3 --unknown released` on a Global registry that binds no name leaves three released rows and no name. `taken_over` then reads the Ledger as a Registry's: `check`, **every mint of every Registry** and the reset itself exit 1 with `E-CONVERGE-REMOVED`, `give [global] another key`, about a key the project never changed. Before 4356f549 the same repository mints `WORD-4` and `DEC-1`. No number is lost; the repository stops. Needs that rare reset, so medium. With the Ledger wholly lost, the reset is refused as empty instead, so that way does not lead here.
Fix tried in a copy: in `taken_over`, `if not any(row.locator for row in head.rows)` for `if not head.rows` (a number released as unknown names no document, so it says no kind). The red test passes, with the 12 of `test_converge_key_kind.py` and `test_converge_global_key.py`. ADR-1.2 needs the exception in its sentence "a row, in any state".
The rest holds: staged check, stale clone, convergence, each `next:`. Low: a Global key changed before any name is bound is refused `E-CONVERGE-PREFIX` with `declare it again in [registries.lexicon]`; it was `[global]`. Convergence said so already.
Faults seen red: check (3), convergence (3), prefix (1), new key (1).

## Item 5, 6820f8aa, c6f313dc, 92f7db52: ACCEPTED, may land

- Horizon: a start the gate refuses is refused, nothing written (3 red under the fault). The line a purge prints still runs. On this repository `setup horizon --plan` of a passing commit took 14.6 s, 0.6 s before: it runs that commit's check.
- Replace ref: 1 red under the fault.
- Sync's plan: over 6 working-tree configurations, plan and act named the same rewrites, or refused with the same error. 2 red under the fault.
- A name's plan reads the remote (2 red). Offline it now exits 2 while the drafted command exits 0. The builder's doubt: a drafted `retire --name` in a stale clone, remote reachable, was refused `E-RETIRE-STATE` and had moved the clone's view, so it does not judge by an old fetch there. Offline it does, and `check` judges the line later.
- `A by B`, `B by A`, and three: refused in the tree, committed, landed, in a drafting tree, with `--now`, and for names' entries. Two merged branches still make the circle; `check` refuses the second line, `sync` records one, and no cycle reaches the Ledger. After a drafted restore of A, `B by A` is refused as `retired`: low, older.

## Item 6, group A: ACCEPTED, may land

Two tests checked by a planted fault, both red (AC-461 horizon, AC-449 empty locator). AC-126's new clause had no test; seven documents tried, each refused `E-MIGRATE-FORM`, nothing written: `test_move_refused_documents.py`. The other tests of this group were read, not planted.

## Cost, this repository in a throwaway clone, git calls exact, times indicative

| Command | Tests branch | Build (6af0e69e) |
|---|---|---|
| `check --tree HEAD` cold / warm | 659 / 39 | 659 / 39 |
| `check` | 47 | 47 |
| `sync` | 142 | 148 |
| `mint adr` / `mint lexicon`, drafted | 10 / 26 | 10 / 26 |
| `retire --by`, draft | 31 | 35 |
| `retire --name --plan` | 16 (0 network) | 26 (2) |
| `ledger reset --plan` | 16 (2) | 18 (3) |

A mint that grants on the remote was not counted.

## Evidence

Branch epic/numbers--audits-judge, on 953ba2a4. Red: `test_reset_wrong_ref_fresh_clone.py` (2 cases, not run as a test: no slot for 15 minutes; both facts come from trials), `test_reset_stale_clone.py`, `test_undeclared_wrong_ref.py`, `test_converge_key_kind_released.py`. Green: `test_reset_wrong_ref_history.py` (2), `test_move_refused_documents.py` (7).

Not covered: the older suites (GitHub), GitHub's own transport, Windows, macOS, a clear beside a wrong ref.

# Second look: 82d274af, 167539ec, epic/numbers--ready-6 (d0586386)

**ACCEPTED: piece 6 may land, with one follow-up (item 4, below).** Judged: only what is new since 953ba2a4, by commands in throwaway repositories, `light` slots.

1. **Item 2 taken out: clean.** `src/tessr/recovery/` and `ledger.py` equal piece 1a's tip 69987c49; `allocator.py` adds the default branch's question alone; none of item 2's helpers or its criterion is left. The other items use none.
2. **beb205d5: holds.** An unreadable High-water file: purge, clear, reset, plan and apply, all `E-ALLOC-MARK`, no network call. In a clone that records no HEAD of the remote, one `ls-remote` comes first, to locate the default branch, then the same refusal; that call is older. An apply with no `--confirm`, offline, now says `E-ALLOC-REMOTE` (exit 2), as the purge does: accepted. **590d230d: read, not tried.**
3. **Join with 1a: holds.** After a clear and after a purge, `main` kept and HEAD moved to `trunk`: the printed way back is refused `E-CONFIG-SOURCE`, its `next:` runs, the way back (with `trunk` in its pull) ends on the push that restores the Ledger; DEC-1 is retired by DEC-2 again, the next mint is DEC-4, `check` 0 findings, in a fresh clone too.
4. **167539ec: right for the case I found.** ADR-1.2 states the exception.

**Follow-up, item 4 (medium, a regression from main, very rare).** Two declaring files, "Gate" adopted as WORD-1 in one clone, the remote's ref rewound, "Gate" adopted as WORD-1 from the other file in a second clone, then the reset the refusal names. It voids "Gate"; two retired rows with a locator and no name remain. Then every mint, `adopt`, `sync`, `setup converge` and the reset are refused `E-CONVERGE-REMOVED`; main mints DEC-1 and WORD-4. It needs every name of the project to be voided: one name left keeps the kind. No number is lost. The printed lines lead out in two steps, another key, then another prefix: `check` passes and mints go on. One clause on the way is wrong: `declare it again in [registries.lexicon]`. To repair: let the reset's epoch say that it is of the Global registry.

**A ref of `notes` that holds the Global registry's Ledger.** Fresh clone: refused here `E-CONVERGE-REMOVED` (`give [registries.notes] another key`; with an active row, `tessr retire WORD-1 --force` too), on main `E-CONVERGE-PREFIX` (`declare lexicon under another prefix, then rewrite each WORD token`). Both misdirect, neither is worse. In the clone that minted, both name a reset that is refused. It belongs to epic/numbers--wrong-ref.
