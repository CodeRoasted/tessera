# Report: the red tests of citations between two projects at different schemas

Branch `claude/schema-upgrade-citations-uhmplv`, started from `contract/schema-upgrade` at `d443a898`. It holds tests, a
fixture and this file, no product code. Criterion: AC-draft-6e5bb0-1.

**Result:** 25 tests are red and 10 are green controls. A minimal prototype, kept off the branch, turns all 35 green.
Five questions for the contract stand below. The first one matters most: one `next:` cannot be followed as printed.

## What is on the branch

| File | What it holds |
|---|---|
| `tests/citations/test_scopes_schema.py` | the 35 tests (22 functions), each bound by `# refs: AC-draft-6e5bb0-1` |
| `tests/support/scopesrecorded.py` | unpacks the fixture, moves a repository to a schema, copies a build that reads another one |
| `tests/fixtures/scope_schema14/recorded.tar.gz.b64` | 17 KB, an archive as text: `pub` and `priv`, and three stores of `pub` that the release fetched |
| `tests/fixtures/scope_schema14/recorded.json` | what the release answered over each store |
| `tests/fixtures/scope_schema14/record.py` | the recorder, run by hand with the release's `tessr`, never by the suite |

## Verified

### The release

`pip install tessr==0.1.0.dev6` in a virtual environment of its own, then the recorder:

```
$ rel/bin/tessr --version
tessr 0.1.0.dev6, build f6314593ec60
$ python3 tests/fixtures/scope_schema14/record.py rel/bin/tessr 14 15
```

It reads schema 14. Its `tessr check --fetched --json` in `priv` gives one finding, `E-CITE-UNKNOWN` at
`docs/notes.md:3:31`, for `pub::ADR-9`. The three other citations are `verified`.

### The defect, on this build

The citing project has moved to 15, `pub` is still at 14, and the clone holds the store that the release fetched:

```
$ tessr check  -> exit 0
✓ 0 findings
tessr: notice[scope]: pub: 4 citations unverified: pub's configuration at its tip is one this build does not read (E-CONFIG-SCHEMA: unsupported value)
  next: tessr system fetch
$ tessr system fetch  -> exit 0
scope pub: kept at 32c61972381c: its configuration at 32c61972381c is schema 14, which this build does not read
```

The `next:` brings nothing, and the line names one commit twice.

### The red run

`python3 -m pytest -n 3 -p no:cacheprovider tests/citations/test_scopes_schema.py`: `25 failed, 10 passed in 16.20s`.
"Old" is the clone with the release's store, "fresh" a new clone.

| Clause | Test (`test_…`) | Red | Why it fails, from the run |
|---|---|---|---|
| The citing repository upgrades first | `the_citing_repository_upgrades_first_and_check_gives_the_finding_of_the_release` | old, fresh | `pub's wrong id at schema 14: exit 0, findings []`, all four `unverified` |
| same, its `next:` run | `the_next_of_the_wrong_id_is_run_and_ends_on_a_clean_check` | 1 | `assert [] == ['correct it ...ub allocated']`: no finding, so no `next:` |
| same, ADR-6.2 | `a_foreign_configuration_of_a_released_schema_holds_its_defects_as_one_of_this_schema` | 1 | at 14 the schema number is blamed, at 15 the unknown key `bogus` |
| The reads answer | `the_reads_answer_at_the_tip_of_a_released_schema` | old, fresh | `resolve pub::ADR-1.2: exit 1`, `E-SCOPE-UNFETCHED` |
| same, the fetch | `system_fetch_fetches_a_tip_of_a_released_schema` | old, fresh | `is schema 14, which this build does not read`, in place of `scope pub: fetched` |
| The Scope upgrades first, fresh clone | `the_scope_upgrades_first_and_a_fresh_clone_is_told_to_upgrade` | 1 | `assert 'tessr system fetch' == 'upgrade tess... system fetch'` |
| same, its `next:` run | `the_next_of_a_newer_scope_is_run_and_brings_the_verdict` | 1 | the same comparison |
| same, a store at a newer tip (ADR-33.2.3) | `a_newer_tip_another_build_fetched_counts_as_none` | 1 | the notice is `pub's configuration at its tip is one this build does not read (E-CONFIG-SCHEMA: ...)` |
| The Scope upgrades first, readable tip held | `the_scope_upgrades_first_and_a_clone_that_holds_a_readable_tip_judges_there` | tip fetched by the release, by this tool | `judged at the tip held, of schema 14`: exit 0; by this tool, the fetch at 14 is refused first |
| The upgrade is enough | `the_upgrade_is_enough_and_the_first_check_judges_the_tip_the_release_kept_out` | store at 14, store empty | store at 14: exit 0, `✓ 0 findings`; empty: `this build reads schema 15, and says it does not` |
| An older schema no release carried | `an_older_schema_no_release_carried_stays_unverified_and_names_the_scope_s_own_move` | fresh, another build's store | fresh: `assert 'tessr system fetch' == "move pub's c... system fetch"`; other: the notice names no schema |
| same, its `next:` run | `the_next_of_an_older_scope_is_run_and_brings_the_verdict` | 1 | the same comparison |
| same, one commit named twice | `the_fetch_never_names_one_commit_twice` | schemas 13 and 99 | `kept at c04af1e45ebc: its configuration at c04af1e45ebc is schema 13` |

### The `.unread` file (point 3)

| Test (`test_…`) | Red | Why it fails |
|---|---|---|
| `no_record_written_before_an_upgrade_outlives_its_first_check` | store at 14, store empty | `check fetched nothing: the store is where the release left it`; `this build reads schema 15, and says it does not` |
| `the_record_of_a_build_that_did_not_read_the_released_schema_does_not_outlive_it` | 1 | `this build reads schema 14, and says it does not` |
| `a_record_older_than_the_upgrade_is_not_told_when_the_fetch_fails` | store at 14, store empty | `--json` still carries `{'schema': 15, ...}`; the notice says that this build does not read 15 |

The record is wrong today for schema 15 itself: a release that kept `pub` out at 15 leaves a file that the new build
obeys. With an empty store, `check` then never fetches, and passes. In these tests `priv` holds no wrong id except where
the finding is asked for, since a finding alone asks for a fetch and would hide the defect.

### The green controls

All ten are named `test_control_…`:

- the recorded release refuses the wrong id alone;
- with both repositories at 15, this tool gives the release's finding, so the red tests ask for something reachable;
- a citing project still at 14 is refused at its `schema` key (ADR-1.2);
- a Scope at 99: exit 0, four citations `unverified`, the notice's first line as stated;
- a Scope at 13: exit 0, four citations `unverified`, in a fresh clone and over another build's store (2 tests);
- the first `resolve` and the first `brief` after the upgrade drop the record, over both stores (4 tests). They are green
  only because this build refuses the store's tip at 14, and that refusal asks for the fetch. A reader of 14 removes the
  refusal, so a build that adds the reader alone turns two of them red (below).

### The `next:` lines, run

- **The wrong id.** After a `check` that fetched by itself it is `correct it to an address pub allocated`. Over a store
  fetched before, the fetch comes first. Both are followed, and end on `check` at exit 0.
- **The older Scope.** `pub` moves to 15 in its own repository, then `tessr system fetch`: the finding is back.
- **The newer Scope.** A copy of the build that reads 99 stands for the upgrade. The verdict comes back, but only after
  a step that the line does not name (question 1).

### They can pass: the prototype

It is in a local copy, never on the branch: 57 lines added and 11 removed in three files of `src/tessr`. The new test
file gives `35 passed in 23.36s`, and the existing `tests/citations/test_scopes.py` gives `32 passed in 333.83s`.
What it had to do:

- read a foreign configuration of a released schema as one of this build's, the number alone changed;
- treat a tip in the store that this build cannot read as no tip, for the stamp, the notice, the fetch and the refusals;
- ignore a record of a schema this build now reads, and take it as a reason to fetch, for `check`, `brief` and `resolve`
  alike, whatever the store holds;
- word the `next:` by whether the schema is newer or older.

Each part removed or loosened in turn, to see that a test holds it:

| The prototype without | Tests that fail |
|---|---|
| a stale record as a reason to fetch, in `check` | 1: the first check, store at 14 |
| the same in `brief` and `resolve` | 2: the controls of `resolve` and `brief`, store at 14 |
| the difference between a released schema and any older one | 4: the tests of schema 13 |
| an unreadable tip in the store counting as none | 2: another build's store, at 13 and at 99 |
| ignoring a stale record when the fetch fails | 2: the failed fetch, both stores |

Each of the five leaves every other test green.

### The gates

- `python3 -m ruff check src tests tools ci` (0.17.3): `All checks passed!`
- The tests that read the repository, `pytest -m "reads_repository and not slow"`: `11 failed, 915 passed, 40 skipped, 20
  errors`. On the contract's own commit `d443a898`, 29 of these 31 fail in the same container. The causes printed there
  are a missing `ssh-keygen`, a shallow clone and network limits, and `the validation of the draft: exit 1` (8 errors),
  which I did not look into. Two came from this branch: an archive with a CR byte, now text and green in
  `test_wire.py`, and the mark below.
- `test_layout.py`, `test_wire.py` and `test_world_waits.py`, with the new file, at the end: `25 failed, 72 passed`,
  the 25 being the red tests.
- `tessr check --tree HEAD`, in a throwaway clone of a local bare remote: 43 `E-CITE-PROVISIONAL` and no other code. 18
  are the contract's own, 24 are in the tests and 1 is in this file; they end when the owner validates the draft.
- **One more test of the suite is red because of these tests**, `test_no_criterion_marked_not_built_has_a_test`:
  `1 criteria are marked 'Decided, not built' and a test states each`. The mark is true until the code exists, so I left
  the contract as it is. The builder removes the line `Decided, not built: …` of the criterion with the build.

## Questions for the contract

I chose nothing here. Each test accepts every answer, unless said otherwise.

1. **What does a user do when the Scope is newer than their own project?** The `next:` is `upgrade tessr to a build that
   reads schema <K>, then tessr system fetch`. Run as printed, the fetch is refused, since `priv` is still at T:

   ```
   $ tessr system fetch  -> exit 1
   tessr: error[E-CONFIG-SCHEMA]: origin/main:.tessera/registries.toml#schema: unsupported value; expected 99, found 15.
     next: the default branch is at schema 15 and this tool reads schema 99: land the schema bump alone, judged by its own configuration (tessr check --tree staged), or run this command with a tool of schema 15 until the bump lands
   ```

   The last arm sends the user back to the build they were told to leave. Should the line name the project's own bump,
   or should the fetch work before it? The test asserts the line as the criterion states it.
2. **Where does the `next:` of the fetch's line stand?** The criterion says that the line "ends on" it. The notice
   prints it on the line below. The tests accept both.
3. **Does the line of `tessr sync` end on the `next:` too?** ADR-33.2.3 says "the line of the fetch", the criterion names
   `tessr system fetch` alone. The tests ask of `sync` only that it names no commit twice.
4. **What do `resolve` and `brief` answer when the fetch that a stale record asks for fails**, and the store holds a
   readable tip: the answer at that tip, or a refusal? No test covers it.
5. **Does `check --json` carry the `next:` of a Scope kept out?** It carries the tip and the schema today. No test asks.

## Inferred, not verified

- The store of "another build" is made with git: the release's store with its tip moved to `pub`'s, and no record beside
  it. No published build reads 13 or 99. I take it that such a build leaves the same refs.
- The record at schema 14 is written by the test in the format the release and this build write. No build that wrote one
  was run against it.
- The "old clone" is a fresh clone given the release's store, its record and the ledgers. The rest of the release's
  runtime state, its index above all, is not in it.
- The recorded later tip is at 15. Once this tool reads 16, the tests that use it need 15 to be a released schema, or a
  new recording.

## Not covered

- Foreign names, a Scope with a Global registry (`pub::<name>`), at schema 14: the fixture declares none.
- The other doors at a released tip: LSP, MCP, the prompt hint, the knowledge folder, `cites` and `citers`.
- Tips older or newer in Local mode, and a citing project that reaches the Scope over a real network.
- `priv`'s bump lands with the hook off. Whether the hook passes it is the other draft's subject.
- Moves, retirements drafted but not recorded, and shapes in `pub` at 14: the release's verdicts were recorded for the
  four citations of the scopes fixture only.
- The full suite was not run on this branch: the new file, the tests that read the repository, and `tests/harness`. Windows and macOS were not run.
