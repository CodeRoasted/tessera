# A repository moves to the next schema with the new build alone

Branch `claude/schema-upgrade-contract-f0e24y`, started from `contract/schema-upgrade-guides` at dc5520fe. `origin/main`
(1c8aa0b8) is merged. Both test branches are merged without their `REPORT.md`.

## 1. Result

A repository on schema 14 now moves to 15 with one changed line, `set schema = 15`, made with the new `tessr` alone. The
circle is gone. The three criteria are built, their new tests pass, and `origin/main` (1c8aa0b8, which landed while I
worked) is merged.

Five tests on this branch stay red, all for one sentence the contract has since reworded (section 4). They pass in the
tester's third branch.

**One point is yours.** While I built, `contract/schema-upgrade` moved from ac6377fb to 2bed8933 and
`contract/schema-upgrade-guides` to 0dcb19ce. The new commits remove the offer to "run this command with a tool of schema
<n> until the bump lands" (RUL-208.5), which your brief says waits for you. I built ac6377fb, so the offer is still
printed. If you confirm the new text, the change is one sentence of `bump_next` (`src/tessr/config/config.py:2315`), and
the merge of the two contract branches.

## 2. What is built

| Part | Where |
|---|---|
| The mapping: one entry for each released schema, 14 today, which changes the number alone | `config/config.py:33`, `RELEASED_SCHEMAS` |
| Its two readers: does this build read that schema, and the configuration as this schema spells it | `config/config.py:1052`, `:1058` |
| History read through it | `config/config.py:2507` `registries_at_many`, `:2558` `readable_at` |
| A foreign tip read through it | `citations/scopes.py:470` `unread_schema`, `:729` `opened` |
| No identity baseline asked of a bump from a released schema; a change of the baseline lands after the bump | `citations/check.py:1466` `bump_baseline_refusal` |
| A newer Default branch: no bump, no repair, one refusal | `config/config.py:2360` `DesiredNewer`, `:2461` `bump_in_flight`; `citations/check.py:1603` |
| `upgrade tessr to a build that reads schema <K>, …` in place of `set schema` | `config/config.py:482`, `:2309` `newer_next` |
| One instruction when the tree and the Default branch both state another number | `citations/check.py:1793` `_beside_desired` |
| A tip in the store that this build cannot read counts as none, in the stamp too | `citations/scopes.py:426` `_generation` |
| The record `.unread` holds only while the build cannot read its schema, then asks for the fetch | `citations/scopes.py:530` `last_unread`, `:541` `outlived`, `:1159`; `engine/service.py:3935` `_lazily` |
| `resolve` and `brief` print the scope notice | `citations/scopes.py:1285` `read_notice`; `doors/cli.py:4682` |
| The `next:` of a tip kept out, in the notice, the line of the fetch, `E-SCOPE-UNFETCHED` and `--json` | `citations/scopes.py:517`; `doors/cli.py:2380`, `:2399` |
| Texts corrected | `doors/client.py:1215`; `foundation/errors.py:764`, `:820`, `:827` |
| The three `Decided, not built` lines removed | `docs/acceptance-criteria.md` |

All paths are under `src/tessr/` but the last. `E-CHECK-BASELINE`'s explanation (`errors.py:827`) was not in your list: it
now says that a baseline of an older schema is refused.

At the next release, raising `SCHEMA_VERSION` past 15 needs one entry in `RELEASED_SCHEMAS`.
Forgetting it fails a test: with the entry of 14 deleted,
`test_each_schema_a_release_tag_carried_is_the_tools_own_or_one_it_reads_in_history` fails, naming the six releases.

## 3. Verified

Python 3.12, 4 cores, `pytest -n 4`. Each row names the commit it ran on.

| Run | Commit | Result |
|---|---|---|
| The three new test files, as the third branch has them, over this code | 4114c6ed | 166 passed |
| `tests/citations tests/registries tests/config`, whole, slow tests included | 30f57c37 | 6 failed, 3506 passed, 5 skipped, 2 xfailed, in 46 min |
| Those six, after the fix below | 4114c6ed | the 5 of section 4 still fail, the sixth passes |
| Ten test files on scopes, identity, bumps and the new criteria | 4114c6ed | 5 failed (section 4), 284 passed |
| `tests/config`, whole | 4114c6ed | 602 passed |
| `test_dogfood`, `test_guide_replay`, `test_next_grammar`, `test_criteria_coverage`, from a full clone | 9ffb3588 | 1 failed, 194 passed |
| `test_dogfood` on `origin/main`, from a full clone | 1c8aa0b8 | 15 passed |
| The 14 files of `doors`, `engine`, `recovery`, `foundation` and `migrations` that name a schema, a bump or a scope notice, but `test_lsp.py`, from a full clone | 9ffb3588 | 229 passed |

**The sixth failure was mine, and is fixed.**
`test_configuration_validations_do_not_grow_with_the_introducing_commits` passes on `origin/main` and failed here: I had
added a parameter to `declared_registries`, which that test replaces. The flag now stands in `FormatContext`
(`config/config.py:150`), and the signature is as before.

**The five of section 4 have no result on `origin/main`**, which does not hold their file. The tester's report gives them
red on the build before this one.

**The failure of `test_dogfood`** is `test_the_validation_of_three_drafts_answers_within_the_engines_answer_bound`. It
expects three grants and finds six, because this branch also carries the contract's three drafts. It should pass once
they are validated.

**In this container's own clone** nine more tests of the system folder fail or stop, since that clone is shallow
(`E-CHECK-SHALLOW`). From a full clone they pass, which is why the runs above say so.

`test_no_criterion_marked_not_built_has_a_test` is green. `ruff check src tests tools ci` finds nothing. `tessr check
--tree HEAD`, in a throwaway clone with a local bare remote, before the last merge: 80 findings, all
`E-CITE-PROVISIONAL`, the draft ids.

### The user's path, published build then this one

One environment: `pip install tessr==0.1.0.dev6` from the package index, a repository with a bare remote, one Entry
minted, cited and edited, then the same environment upgraded to this branch.

```
$ tessr --version
tessr 0.1.0.dev6, build f6314593ec60
$ tessr check
✓ 0 findings
=== upgrade
$ tessr --version
tessr 0.1.0.dev6+unreleased, build 7e5c9599b212
$ tessr check                                          -> exit 1
tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#schema: unsupported value; expected 15, found 14.
  next: set schema = 15
$ tessr mint spec "Too early"                          -> exit 1
tessr: error[E-CONFIG-SCHEMA]: origin/main:.tessera/registries.toml#schema: unsupported value; expected 15, found 14.
  next: the default branch is at schema 14 and this tool reads schema 15: land the schema bump alone, judged by its own configuration (tessr check --tree staged), or run this command with a tool of schema 14 until the bump lands
$ (the line changed) tessr check                       -> exit 0
✓ 0 findings
stamp: worktree 7704874be667, 1 path differs (71fc3e5c1e97) · worktree (default branch at schema 14, this tool reads schema 15) · ledgers b2c21355b76c
$ git commit -qam "Move the configuration to schema 15"  -> exit 0, through the hook 0.1.0.dev6 installed
$ tessr check --tree HEAD                              -> exit 0
$ git push -q origin main; tessr check --tree default  -> exit 0
$ tessr mint spec "The next one"                       -> exit 0
SPEC-2	docs/spec/SPEC-2.md
$ git show --numstat --format= HEAD
1	1	.tessera/registries.toml
```

## 4. Where a test and the contract disagree

I built the contract and left the tests as they are.

- `test_scopes_schema.py` on this branch expects `upgrade tessr to a build that reads schema 99, then tessr system
  fetch`. The contract says `then run tessr check: it names this project's own schema bump, if one is due`. Five tests
  are red for that alone:
  - `test_the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade`
  - `test_the_scope_upgrades_first_and_a_clone_that_holds_a_readable_tip_judges_there`, both cases
  - `test_the_next_of_a_newer_scope_is_run_and_brings_the_verdict`
  - `test_a_newer_tip_another_build_fetched_counts_as_none`
- The third branch (`claude/schema-upgrade-tests-consolidate-tf5or9`) already has the contract's words. I ran its tests
  over this code in a scratch worktree, and did not merge it.

## 5. Choices a reader would not guess

- **The commit hook and `check --tree staged` do not fetch for an outlived record.** RUL-187 keeps a passing commit off
  the network. The contract asks for the fetch of "the first command-line `check`"; I kept RUL-187 for the staged tree.
- **Only the scope that the argument names counts for `resolve` and `brief`.** A `brief` of a local Address that cites a
  Scope fetches nothing, as today.
- **`resolve` and `brief` print the notice whenever `check` would**, so also after an ordinary failed fetch, or over a
  newer tip kept out. Under `--json` it is `scopes`, in `check --json`'s form with no Citation listed, and absent when
  there is nothing to say.
- **A tip another build left in the store is named from the store itself**, with no fetch, when no record stands beside
  it.
- **When the tree and the Default branch are both newer than the tool**, the higher number alone is answered. When they
  are equal, `check` locates the refusal at the tree, and `brief`, `resolve` and `find` at the Default branch. The contract states no
  location for those three; the third branch's test does.
- **The repair of a broken configuration is not read through the mapping.** When a Default branch breaks right after its
  bump, the last valid configuration may be of schema 14. The keys it would lend are a way of judging, so they are not
  taken, as before this build.
- **Two reads of history stay plain TOML**, the advance of an identity baseline and a Registry's adoption commit. They
  compare keys that schema 14 and 15 spell alike.
- **The marks inside the decision records stay** (`decided, not built` in ADR-1, ADR-6, ADR-8 and ADR-33): ADR-1.2 says
  they leave with AC-609. One more stands in a criterion, in the clause of AC-125 on the bump of an unreleased schema.
  It is now built, and your brief named three lines, so I left it.

## 6. Not run

- **`citations` and `registries` whole, after the last two changes** (the `FormatContext` flag, and the merge of
  `origin/main`, which changes no Python file under `src/`). The run takes 46 minutes here. I ran the files that the flag
  touches.
- **Most of `tests/doors`, `tests/engine`, `tests/kb`, `tests/recovery`, `tests/migrations`**, `test_lsp.py` among them. I stopped that run after
  about 3 %, no failure, for lack of time.
- **`test_action.py`, `test_install.py`, the rest of the slow tests, Windows and macOS.**
- **A real raise to schema 16**: I tested the forgotten entry by deleting the one of 14.
- **A pull request squashed on merge**, large histories, and a Scope over a real network.
- **Inferred, not run:** the LSP and MCP doors read a foreign tip of schema 14 like the others, since they open the store
  through the same function.

## 7. The first open risk

**A key renamed by a later schema.** The mapping rewrites a configuration only where it is validated. The advance of the
identity baseline (`citations/baseline.py`, `node_keys`) and the comparison of a bump (`check.py`, `_bump_changes`) read
the older file as plain TOML. The day a schema renames a key they compare, the new entry of the mapping will not reach
them, and the bump could be refused for its own rename. No test fails on that today: from 14 to 15 no key moves.
