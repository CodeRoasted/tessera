Status: running

# Epic: the check

**Goal.** `tessr check` says the truth: the hook, the working tree, CI and a colleague's clone give one verdict for one tree, an upgrade changes no verdict, and a citation never changes its meaning in silence.

**Branch:** `epic/check`; pieces on `epic/check--<piece>`, accepted pieces on `epic/check--ready-<piece>`.
**Base:** `origin/main` at `0e2b4969`. **Started:** 2026-12-23 17:43 UTC. **Last push due:** 2026-12-25 06:30 UTC.

## Pieces

| Piece | State | Branch | Commit |
|---|---|---|---|
| 1. Schema upgrade, judge | the judge is at work since the owner's word; whole suite on GitHub: run 51401693718, not started by this epic | `heph/schema-upgrade` | d2a1c153 |
| 2. Renamed files, judge | the judge is at work (report in the container, `/home/user/lab/verdict2/REPORT.md`); whole suite on GitHub: run 51407786276, not started by this epic; the branch holds main, its contract and all its tests | `heph/dated-places` | 5dad3b1e |
| 3. What falsifies a citation | contract written (`epic/check--falsified`, 81279967), with its reviewer; a builder on findings 4, 31, 38 (`epic/check--falsified-build-a`); then the missing tests, then 1, 3 and 6 | `epic/check--falsified` | 81279967 |
| 4. The hook's one verdict | red tests being written from `contract/hook-one-verdict` | `epic/check--hook-tests` | |
| 5. The rest of the audits | contract accepted with corrections by its reviewer; its designer corrects it (r2675g 14, 15); a tester on the ten findings the review left alone; b9rubb 8 is a piece of its own, after `contract/ledger-trust-2`, not for dev7 | `epic/check--audits`, `epic/check--audits-tests` | 98189fe9 |
| 6. Many registries | red tests written: 28 of 44 fail today, all 44 pass with the older patch d and the shallow boundary in its key; the build waits for the verdict on piece 2 | `epic/check--many-tests` | 7cdf61c4 |
| 7. Search for a tree judged two ways | waits for 3 and 4 | | |

## Decisions

- The session's own instructions name `claude/the-check-epic-54h4t4`; the owner's brief names `epic/check`. The brief decides.
- One container of 4 cores: a machine-wide lock of four one-core lanes; a run is split into parts over them.
- Findings r2675g 18 and b9rubb 3 (files that are not UTF-8) leave piece 5: they are built on `claude/tessr-defects-repair-ud8fyk`, judged outside this epic. Findings 2, 18, 19 and 20 are with `epic/numbers`. Piece 5's diff repair (irqnc6 7, fkircz 36) lands after that branch, which changes the same function.
- Piece 5, older decisions accepted: one list of loosening keys for the repair and the bump; `check` may refuse a file that cites its own future id; a declaration holds the documents it does not number. Refused in part: "unless the change only tightens" does not reach `cite_policy` and `lifetime`, which loosen in both directions; leaving out every line a move rewrote would hide an old path left in a comment on it; for a Registry that the last valid configuration lacks, the tree's own keys are read, not the defaults.

- Piece 6, points its tester left open. (a) Where documents cite entries, a first check still reads R×V versions, even with patch d (414 reads at 65 registries and 6 versions; inferred cause: `identity.adoption_commit` walks once per registry). Real documents cite, so the builder measures it at 200 registries and takes the adoption commits from the same walk if they cost more than about a second; otherwise it is stated as a limit. (b) A run of `"new"` that reaches the shallow boundary, and (c) a version that does not parse inside the run: no record decides the baseline; the tests keep today's answers, since this piece changes the cost and no verdict. (d) The draft criterion AC-draft-ca41c2-1 is to be listed in ADR-21, section 6, by the builder's documentation commit.
- Piece 6, for its builder: keep `rollout.baseline(git, coordinate, key, start)` and `rollout._baselines`, whose writer asks `failed()` itself (AC-312); the boundary comes from the clone's own file, never from a linked worktree's git directory; the answer is kept before the horizon applies, for at least 4 commits.

## Red tests on GitHub, for the builders of pieces 1 and 2

`main` at `0e2b4969` passes (run 51398375835, a push: without the slow half). On the two branches, 2026-12-23:

- `heph/schema-upgrade` d2a1c153, run 51401693718 (part 1 not ended when read):
  - `test_cli_next_paste.py::test_every_clause_of_a_next_carries_a_command_or_none_and_its_text_says_which`: "upgrade tessr to a build that reads schema {}, then run tessr check: …" holds a command in its prose.
  - `test_wire.py::test_ac186_an_autocrlf_checkout_holds_its_commits_bytes`: `tests/fixtures/schema_upgrade/scopes.tar.gz` holds a CR byte.
- `heph/dated-places` 47f5d40b, run 51401483559 (both repaired at 5dad3b1e says its commit; not yet verified):
  - the same test of `test_cli_next_paste.py`: 'run git fsck in this clone to see what it lacks'.
  - `test_cli_next_paste.py::test_every_command_a_next_names_pastes_in_bash_and_zsh`: one command does not paste.
- Both: `test_dogfood.py::test_the_validation_of_three_drafts_…` (slow) counts more grants than three. Inferred: the branch's own drafts; the judge of piece 1 verifies it.

## Questions for the owner

A question is written here with its recommendation and never waited for.

1. **Piece 2: may a file moved to the name that another entry leaves, in the same branch, be refused?** The contract says so since 54651ab3: `ADR-6` leaves `other.md`, `ADR-5` takes that name; `check` refuses `ADR-5` `E-ENTRY-UNBOUND` and the other file `E-ENTRY-UNREGISTERED`, and the way is two landings with `tessr sync` between. The owner's promise has no such exception: "a document that nobody edited is never refused after a rename". Recommendation: accept it for dev7 if the printed `next:` leads out and cannot bind a number to the wrong document, which the judge of piece 2 verifies; otherwise it holds the release.

**Answered on 2026-12-23:**

1. RUL-109, RUL-13 and RUL-38 stand: a declaration's commit holds no document it does not number. In place of the change, `setup declare` prints a commit that leaves those documents out, names them, and says to adopt them once the declaration has landed. It must run as printed. It builds on `contract/ledger-trust-2`, which lands first; it is not for dev7. Branch: `epic/check--declaration`.
2. A prefix changed twice before it lands: if no record decides it, the simplest rule that never leaves a citation as plain text in silence. A finding is enough, no rewrite is needed. With the reviewer of piece 3's contract.

The whole suite runs on GitHub: `gh api -X POST repos/CodeRoasted/tessera/actions/workflows/tests.yml/dispatches -f ref=<branch>` works from this session (`gh workflow run` is refused, being no REST call). Look first for a run already on the same commit.

## Changes outside the files owned

None yet.

## Ready

None yet.

## Next step

At work, as of 18:13 UTC: two reviewers (contracts of 3 and 5), testers (4, 6), a builder (3: findings 4, 31, 38), the instruments of the judges (1, 2; in the container only, `/home/user/lab/judge1` and `judge2`). After each review: corrections by the designer, testers for the clauses with no test, builders, a judge. The judge of piece 1 is at work (report in the container, `/home/user/lab/verdict1/REPORT.md`); the judge of piece 2 too, on 5dad3b1e. Piece 4 is built on top of piece 1.
