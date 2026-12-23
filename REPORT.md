# Moving a repository to the next configuration schema

## 1. The decision

**The repair: the new build reads, in history only, the configuration of every schema a release has carried.** The
user then types one line, `schema = 15`, and commits it. No identity baseline is needed. Each Citation is still judged
through its whole history, so nothing changes meaning in silence.

ADR-6.2 already promised this reader "from the first release on". It was never built. That gap is the loop: the new build
asks for a baseline because it cannot read the history, and only the old build can write that baseline.

**Decided, with the simplest rule that keeps the contract's promise:**

1. **A schema counts as released once any version of `tessr` on the package index has carried it,** a development version
   included. The promise is made to whoever upgrades, and the defect was met by someone who installed 0.1.0.dev6. The
   index answers the question with no judgement to make. Today that is schema 14, in 0.1.0.dev1 to 0.1.0.dev6. The rule
   covers reading schemas in history and starts no other promise tied to the first release; ADR-1.2 and ADR-6.2 say so.
2. **A bump from a released schema may carry documents.** Without it, the second loop of section 3 has no way out with
   the new build alone.

**Only the owner can decide, left aside here:**

1. **Should RUL-213 still keep documents out of the bumps of Tessera's own repository, once schema 15 is released?** It
   is a ruling, so I did not touch it. My recommendation: keep it. It costs nothing, and a bump of one line is easier to
   review.
2. **Should the commit hook judge every file when the commit changes the schema?** Today it judges the changed files, so it
   passes a bump that the full check then refuses `E-SHAPE-LINES`. My recommendation: yes, as a change of its own. The
   contract holds without it, since step 2 of UG-15.5 runs the full check first.

**What breaks if it is wrong.** Each raise of the schema adds one mapping that is kept for good. For 14 to 15 it changes
the number alone. A later mapping that misreads a key would read an old section wrongly, in silence. ADR-6.2 now asks for
its proof: one history judged before and after the bump, verdict for verdict.

| Repair | The user types | What it stops protecting | Size | Verdict |
|---|---|---|---|---|
| **History reader** | `schema = 15`, one commit | nothing found in the trials | 20 lines tried | recommended |
| The bump declares the baseline too | two lines, with a commit id to copy | a Citation already broken on the Default branch passes for good | 5 lines tried | no: silent loss |
| The new build accepts a baseline-only commit at the old schema | two commits, two landings | the same | not built; its effect played by hand | no: the same loss, more steps |
| `tessr init` writes the baseline | nothing at first, then the same loop after the first document edit | nothing | small | no: helps nobody for long |
| One command writes the step | one command | depends on the repair under it | a new command | no: it would write one line |

## 2. What each rule protects

- **ADR-1:** without one schema per build, a build would judge a file by rules the file does not declare.
- **ADR-6:** without the identity rules, a Citation would silently follow whatever section now holds its Address.
- **ADR-8:** without a bump judged apart, a branch could loosen the very rules that judge it.
- **`E-CHECK-BUMP` (AC-119, AC-125, AC-585):** without it, a bump over unreadable history hides a rewritten section.
- **The identity baseline (AC-125, `E-CHECK-BASELINE`):** without its check, declaring it turns every earlier break into a
  pass.

## 3. Verified

Builds: `old` is `tessr` 0.1.0.dev6 from the package index; `new` is main at `a679143`; `reader` and `both-in-one` are that
main with a trial patch, in scratch folders only. `reader` grew over three versions: the reader, then documents
allowed beside the bump, then the newer-schema refusal. Each case ran on the version that first carried it. Every repository was a throwaway, with a local bare remote or none.

**The loop, reproduced with `new`:**

```
$ tessr check                  E-CONFIG-SCHEMA, next: set schema = 15
$ git commit -m bump           E-CHECK-BUMP, next: declare [identity] baseline = adfb84c1... and land it alone, ...
(pasted as printed)            E-CONFIG-SYNTAX at 30:12
$ git commit -m baseline       E-CONFIG-SCHEMA, next: set schema = 15
```

In Local mode, the first two steps gave the same refusals.

**The deciding trial.** A section cited by `README.md` was rewritten on main by a commit no check judged. The old build says
`E-CITE-IDENTITY`. Then the bump, and `tessr check --tree default`:

```
both-in-one   ✓ 0 findings                                      [exit 0]
two landings  ✓ 0 findings                                      [exit 0]
reader        E-CITE-IDENTITY: ADR-1.1 cites "Errors"; ...      [exit 1]
```

The old build refuses to declare that same baseline, `E-CHECK-BASELINE`.

**The recommended repair, `reader`:**

| Case | Result |
|---|---|
| Remote, no baseline: `schema = 15`, commit, land | commit passes; `check --tree default` 0 findings; `tessr mint` works |
| No remote | the same |
| Protected main, which gained a document edit meanwhile | branch, merge commit and landed main each 0 findings; `both-in-one` is refused at the merge |
| Baseline declared, a document edited since | bump passes, 0 findings after landing; `new` refuses it |
| Cited section rewritten before, in or after the bump, with and without a baseline | `E-CITE-IDENTITY` all six times |
| Two people bump on two branches | both merges clean, 0 findings |
| Unregistered file beside the bump | `E-ENTRY-UNREGISTERED` |

**A second loop, on main today.** With `enforce = "new"`, an old Entry that grew past `max_lines` passes at schema 14 and
is `E-SHAPE-LINES` at 15, `next: shorten ADR-1`. Even with a baseline declared, `new` refuses the shortening beside the bump
(`E-CHECK-BUMP`) and before it (`E-CONFIG-SCHEMA`). With `reader` and documents allowed beside the bump, both commits pass.

**`tessr init` writing the baseline.** Declared at the first landed configuration, it was refused at the bump after one
document edit: "a commit since it changes a judged path". The commit before that configuration is refused as a baseline.

**The older build is worse than its message.** In a repository at schema 15 that declares a baseline, dev6 says `next: set
schema = 14`, and then:

```
$ tessr check                  ✓ 0 findings
$ git commit -m downgrade      [exit 0]
$ tessr check --tree HEAD      ✓ 0 findings
```

Main at schema 15 also passed `tessr check` after a file of 16 was lowered to 15. With a trial patch, the check and the
commit are refused with the new `next:`. This session's own MCP server, pinned to dev6 in `.mcp.json`, failed to start on
that same wrong advice.

**Checks on this branch.** `tessr check`: 0 findings. `tessr check --tree HEAD`: 11 findings, each
`E-CITE-PROVISIONAL`, the two provisional ids. `test_criteria_coverage.py`: 47 passed, main merged in. The
replay of UG-1 and UG-15: 0 differences.

**The validation plan** (`tessr draft stop --plan`, nothing written) grants the two drafted criteria their numbers and
rewrites their citations, this report's included. Run it again before you validate, since main moves.

## 4. What I wrote, and where

| Where | What |
|---|---|
| AC-draft-3b2d9d-1 | the sequence, clause by clause, each with what makes its test fail |
| AC-draft-3b2d9d-2 | what a build prints when the file is newer, and that the number is never lowered |
| ADR-6.2 | what a released schema is, its reader, and the bump that needs no baseline |
| ADR-8.2 | documents beside a bump; the number only rises. The repairs not chosen are in ADR-8.5 |
| ADR-1.2 | the two `next:` lines of a file of another schema |
| AC-119, AC-125, AC-585 | the clauses that now hold only for a schema no release has carried |

A build older than the file prints: `upgrade tessr to a build that reads schema <K>, and leave schema = <K> as it is`.

**The guide is in a commit of its own, `1b1340a`. Land it with the build, not before:** it describes the new behaviour. The
sentences that change:

- **UG-1.6:** "When `tessr check` then refuses the configuration with `next: set schema = <n>`, follow UG-15.5: it is one
  line, in one commit. When it asks you to upgrade `tessr`, a colleague has already moved the configuration: upgrade yours,
  and never lower the number."
- **UG-15.5:** three numbered steps, the commands, and "You need no identity baseline".
- **UGD-7.1.14.2:** "A bump needs an identity baseline" becomes "The history a bump is judged through".
- **UGD-7.1.14.1, the order of a split change in UGD-7.1, UGD-8.3.2.4, and two rows of UGD-20.3:** one phrase each.

## 5. For the builder

**Six existing tests turn red.** No other test I ran did (section 7 lists what I did not run).

| Test | Change |
|---|---|
| `test_ac585_a_bump_that_also_changes_a_judged_path_is_refused_e_check_bump_before_c2` | use an unreleased schema for N (13, not 14) |
| `test_ac585_a_read_point_of_another_schema_covers_nothing_the_citation_is_e_cite_history` | the same |
| `test_ac119_the_hook_adopts_nothing_during_a_bump` | at 14, expect `E-ENTRY-UNREGISTERED`; keep `E-CHECK-BUMP` at 13 |
| `test_ac125_a_bump_the_identity_baseline_does_not_reach_is_e_check_bump` | the new `next:`, value quoted, old build named |
| `test_ac125_with_the_bump_staged_on_no_identity_baseline_it_is_e_check_bump` | the same |
| `test_ac125_a_bump_that_changes_the_identity_baseline_is_e_check_bump` | `next:` `commit the schema bump alone, then the change to identity.baseline` |

- The reader belongs in `readable_at` and `registries_at_many` (`src/tessr/config/config.py`). Leave `validate_documents`
  alone: it judges the present.
- `bump_baseline_refusal` (`src/tessr/citations/check.py`) returns nothing for a released schema, except when the bump
  changes the baseline.
- Refuse a newer Default branch before both `bump_in_flight`'s use and `_repairing`. If `bump_in_flight` only stops
  matching, the code falls through to `_repairing`, which by my reading would accept the lowered file as a repair.
- `bump_next` and `_const_next` each need the newer-schema text. The text of `E-CHECK-BUMP` in `errors.py` still says "or
  not on an identity baseline".
- The list of released schemas is data that each release must extend. Nothing checks that yet.

## 6. Inferred, not tried

- dev6 cannot be corrected: a colleague who keeps it still reads `set schema = 14`. Only the guide and an upgrade help.
- Moving a CI pin in the bump's own commit rests on AC-585. I ran no GitHub workflow.
- Skipping a version, 14 straight to 16, should work, since each build keeps every reader.

## 7. Not covered

- **The full test suite on the trial patch.** I ran the files on bumps, baselines, unread history, schema and repair, and
  parts of `test_check.py`, `test_horizon.py`, `test_move.py`, `test_check_split_refusals.py`, `test_released.py` and
  `test_forms_required_set.py`. `test_ledger_unreadable.py`, `test_check_reads.py`, `test_identity_owners.py` and
  `test_action.py` gave no result or were not run.
- **The exact `next:` texts.** The trial patch printed close variants of three of them, not the final words.
- **Foreign scopes** at another schema, Windows and macOS, and large histories.
- **The `writing-rules` skill** you named is no longer on main (removed in `f4744ae`). I followed ADR-24.2 instead.
- Main moved during the work. I merged it twice; the one conflict was two criteria added at the same place.
