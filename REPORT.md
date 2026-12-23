# Red tests for the audit's findings 1 to 4 and 11 to 21

Tester's report on `src/tessr` at `eac7a81` (`origin/main`), 2026-12-23. It answers the audit's `REPORT.md` on
`claude/adr-audit-tessera-5orxyi`. No product code changed; nothing was run against this repository's own registries.

**Result.** I reran all 15 trials, and all 15 behaviours occur. **14 are defects**, and each has a red test. **Finding 4 is
refuted as a divergence**: its record states a condition the audit's quotation leaves out, so it has no test.

The 9 test files hold 39 failing cases. Four neighbours are worse than what the audit reported:

- **Finding 3.** When the cited section *moved*, `fix` and `sync` write the wrong Address (`LAW-1.2` where the section is
  now `LAW-1.3`), and `check` is green.
- **Finding 19.** If the citing file is long enough, there is no crash: `sync` says “nothing to sync”, and the landed merge
  is red.
- **Finding 18.** `tessr draft stop --digest`, the human's validation, crashes the same way after the number is granted.
- **Finding 12.** Four more configuration changes pass the hook and turn `main` red.

Suggested order of repair: 1, 2, 18, 3, 19, then 11, 12, 13, then 14, 15, 16, 20, then 17, 21.

## 1. The table

Paths start at `src/tessr/`. Tests start at `tests/`. “Easy” means that a throwaway repair of a few lines turned the tests
green, except where the row says otherwise.

| No. | Verdict | Record that decides | Test (section 2 quotes its failure) | Lines to change | Repair |
|---|---|---|---|---|---|
| 1 | Reproduced | ADR-1.3 “each old token has exactly one rewrite … never a guess”; AC-282 | `citations/test_check_former_prefix_meaning.py`, `…never_sends_a_citation_into_another_registry` (`fix`, `sync`) | `citations/check.py:3731` `former_error`, called at `:4988`; **and** `engine/service.py:3763` `_former_rewrites`, for `sync`. `registries/converge.py:679` `prefix_refusals` already knows the refusal | Easy, two sites |
| 2 | Reproduced | ADR-6.2 “restates a proof the branch already holds … never a guess”; AC-57 | `citations/test_identity_landing.py`, `test_sync_confirms_no_section_the_branch_never_proved` | `engine/service.py:5817` rewrites before `:5823` computes the landing lines: compute them first. The plan must list them too | Easy; the plan's part not tried |
| 3 | Reproduced, worse | ADR-8.2 “No finding is hidden behind another”; ADR-6.2; AC-276 | `citations/test_check_former_prefix_meaning.py`, `…the_cited_section_was_replaced`, `…_moved` (`fix`, `sync`) | `check.py:3731`, `:4988`; `service.py:3763`: the identity judge must read a former-prefix token that names a section | **Hard**; no repair tried |
| 4 | **Refuted** as a divergence | ADR-6.2 keeps a line's commit only when it is rewritten “from a `section` line's source to its target”; UGD-8 says the same | None: decision A | None | n/a |
| 11 | Reproduced | ADR-8.2, `--changed`: “never a green that the merge turns red” | `citations/test_check_changed_gate.py`, `…deletion_of_a_document_an_earlier_commit_moved` | `check.py:4843` `in_scope`, used at `:4945` | Medium; decision B |
| 12 | Reproduced, wider | ADR-8.2 “the commit that changes a prefix carries the rewrite of every old token”; ADR-26.2; AC-282 | same file, `…a_configuration_change_that_breaks_untouched_files` (6 cases) | `check.py:4770-4773`, where `changed_only` is decided; `:4825` for `ignore.toml` and `moves` | Medium; one exception, decision C |
| 13 | Reproduced | ADR-8.2 “A Citation the change judges never passes without a verdict”; AC-74 | same file, `…a_new_citation_of_an_entry_whose_file_is_gone` | `check.py:2594` `withheld_states`, called at `:4987` | Easy to medium |
| 14 | Reproduced, wider | ADR-8.2 “a repair never grants itself leniency”; AC-381 | `citations/test_check_repair_leniency.py`, `…its_own_untracked_links`, `test_a_repair_does_not_drop_a_key…` (2) | `check.py:1803-1807` `LENIENT_LISTS`, `LENIENT_REGISTRY_KEYS` | Easy; decision D |
| 15 | Reproduced | ADR-8.2 “a commit judged by its own configuration never loosens it”; AC-119 | same file, `test_a_schema_bump_does_not_drop_a_key…` (2) | `check.py:668` `_bump_changes` | Easy; decision D |
| 16 | Reproduced, wider | ADR-33.2.2: an id after the repository's own scope is a local Citation; ADR-7.2 | `citations/test_citations_own_scope.py` (3) | `citations/citations.py:169` `padded_pattern`; `:1289-1290`, which drops the token; `FOREIGN`, which cannot read a Provisional id | Easy |
| 17 | Reproduced | ADR-4.2; AC-339 names `"{PREFIX}.{label}.{n}"` as refused | `documents/test_forms_label_between.py` (2) | `documents/forms.py:195` `parse_syntax` | Trivial |
| 18 | Reproduced, wider | ADR-7.2 “One table”; ADR-8.2; AC-275; AC-276; AC-212 | `citations/test_citations_rewrite_bytes.py` (5) | `citations/citations.py:1397` `rewrite_spans`; **and** `migrations/migrate.py:217` `unified`, a second strict decode that stops `fix` and `fix renumber` | Easy to medium |
| 19 | Reproduced, worse | ADR-6.2; AC-57 | `citations/test_identity_landing.py`, `…with_uncommitted_lines_in_a_citing_file` (3), `…does_not_lose_its_landing_line` | `citations/identity.py:617` `at_tree`: blame the landing tree's bytes when its commit is not `HEAD` | Easy |
| 20 | Reproduced | ADR-5.2; AC-23 | `registries/test_adoption_far_number.py` (2, about 40 s each while red) | `registries/converge.py:195` `skipped_runs`: walk the held numbers, not the range. Callers `:136`, `engine/service.py:7152` | Easy |
| 21 | Reproduced, wider | ADR-8.2 “keeps the nodes its form still reads”; AC-378 | `citations/test_check_refused_form_links.py` (3) | `citations/identity.py:1590` `_masked_titles`: read the masked form with the same leniency as `node_facts`, `:1503` | Easy |

## 2. Verified: what each trial and test printed

The tests run on the unmodified tree of this branch with:

```
PYTHONPATH=src python3 -m pytest -q --tb=short tests/<file>
```

| File | Result |
|---|---|
| `citations/test_check_former_prefix_meaning.py` | `6 failed in 74.67s` |
| `citations/test_identity_landing.py` | `5 failed in 55.02s` |
| `citations/test_check_changed_gate.py` | `8 failed in 86.66s` |
| `citations/test_check_repair_leniency.py` | `5 failed in 44.50s` |
| `citations/test_citations_own_scope.py` | `3 failed in 25.03s` |
| `citations/test_citations_rewrite_bytes.py` | `5 failed in 13.80s` |
| `citations/test_check_refused_form_links.py` | `3 failed in 17.67s` |
| `documents/test_forms_label_between.py` | `2 failed in 10.08s` |
| `registries/test_adoption_far_number.py` | `2 failed in 80.01s` |

Trials ran in throwaway repositories with a local bare remote. “Commit” below is a commit through the installed hook, and
“default” is a full `tessr check` of the landed tree.

**1.** `adr` takes the prefix `RFC` in the edit where `rfc` gives it up. `tessr fix`, then the refusal's `next:` (“choose another
prefix”), then `tessr fix`. The test fails with `'See MEMO-1.\n' == 'See LAW-1.\n'`: the Citation now names the other
Registry's Entry. `tessr sync` does the same, and `fix --plan` plans it:

```
rewrote stale ADR-1 -> RFC-1 at docs/adr/ADR-002-second.md:3:5
```

**2.** Nobody touched `other.md`, nor confirmed anything:

```
tessr: error[E-CITE-IDENTITY]: other.md:1:12: ADR-1.3 cites "Three"
$ tessr sync
rewrote stale ADR-1.2 -> ADR-1.4 at notes.md:1:5
appended to .tessera/moves for the landing of ADR-1.3: confirm	ADR-1.3	Three	Different	fa89af68…
$ tessr check
✓ 0 findings
```

`sync --plan` lists only the rewrite. Test: `('E-CITE-IDENTITY', 'other.md:1:12') in []`.

**3.** Section 2 was replaced on `main`, then the prefix changed. `tessr fix` writes the new prefix, prints `fixed: 1 rewritten,
0 left`, and `check` is green. Without the prefix change, the same history gives `E-CITE-IDENTITY`. Tests:
`'E-CITE-IDENTITY' in []` and, for a section that moved, `'See LAW-1.2 here.\n' == 'See LAW-1.3 here.\n'`.

**4.** As the audit says, `fix` prints `2 rewritten, 1 left`, and the next `check` finds nothing. Control: when the move is
recorded by a `section` line (`tessr fix renumber ADR-1.2=ADR-1.4`), the neighbour stays refused:

```
1 error[E-CITE-IDENTITY]: notes.md:1:17:
```

That is the condition of ADR-6.2, and UGD-8 says of every other rewrite that a Citation “you write or rewrite now means what
its Address holds now”.

**11.** One commit moves an Entry's file, and the next deletes it. Commit exit 0; default exit 1, `E-ENTRY-UNBOUND`. The same
happens on `main` and with `check --changed` on the working tree. Test: `returncode=0`.

**12.** Commit exit 0 and default exit not 0, for each of: a prefix, a storage path, a file-name template, a new Registry, an ignore
item removed, a `confirm` line removed, the moves file removed, and the prefix of a Registry kept in one file. Test, for the prefix:

```
AssertionError: the hook passed what the full check refuses: [('E-IGNORE-STALE', '.tessera/ignore.toml:3:1'),
('E-CITE-STALE', 'plan.md:1:5'), ('E-CITE-STALE', 'quoted.md:1:5')]
```

Control: removing a file from `citations.history` is refused by the hook (exit 1), as it should be.

**13.** A new Citation of an Entry whose file is gone: commit exit 0, default exit 1. Test: `returncode=0`.

**14.** The repair alone exits 1 with `E-LINK-TARGET`; the repair that adds `links.untracked` commits. A repair that drops
`cite_policy = "strict"` or `lifetime = "temporary"` passes too. Tests: `[] == ['E-LINK-TARGET']`, `[] == ['E-CITE-PADDED']`,
`[] == ['E-CITE-FROM']`.

**15.** For each of the two keys:

```
schema unchanged, key removed on the branch: exit 1 error[E-CITE-PADDED]
bump alone:                                  exit 1 error[E-CITE-PADDED]
bump + key removed:                          exit 0
```

**16.** With the own scope `remote`, `remote::DEC-001` prints nothing, and the bare `DEC-001` gives `E-CITE-PADDED`. The
same is true of a wrong width (`E-CITE-WIDTH`) and of a Provisional id (`E-CITE-PROVISIONAL`). Control: an unknown number and a
former prefix are refused after the own scope, as they should be.

**17.** `tessr` prints `valid (worktree)` for `"{PREFIX}.{label}.{n}"` and `"{n}.{label}.{PREFIX}"`, for headings and for items.

**18.** `tessr sync` with one Latin-1 byte on the line that cites the draft:

```
error E-ENGINE-INTERNAL … a failure while sync ran (its effect may be partial) … UnicodeDecodeError: 'utf-8' codec can't
decode byte 0xe9 in position 3 … exit 2
```

`registry move`, `fix`, `fix renumber` and `draft stop --digest` stop the same way. After `draft stop --digest`, the ledger
holds the number, the draft file is replaced by `ADR-003-third.md`, and the Citation still names the draft. Control: the bad byte on
another line does no harm.

**19.** `tessr sync`, `sync --plan` and `fix confirm`, with a citing file that is longer than its landed version:

```
E-GIT … exit status 128: fatal: file plan.md has only 1 line … exit 2
```

With a draft waiting, `sync` stops there after the number is granted. The silent variant:
`sync` prints “nothing to sync” and the merge is refused `E-CITE-IDENTITY plan.md:2:7`; with the line committed first, it is green.

**20.** `tessr adopt` of a file numbered `202612231507`: `E-ENGINE-LOST`, exit 2 after 91 s, with the row already on the remote.
`adopt --plan` hangs before any grant, and `setup converge` hangs when it creates the ledger. An eight-digit date takes 2.0 s.

**21.** A label held twice, or a required label missing, with a link in a title. Test: `['E-ENGINE-INTERNAL'] == ['E-FORM-LABEL']`.
It lasts after the repaired form has landed, because the walk reads the history. Control: without the link, `E-FORM-LABEL`.

### Checks on the tests themselves

- **Controls.** With the trigger taken out, the tests of 3, 18, 19, 20 and 21 pass, so it is the trigger that fails them.
- **Throwaway repairs** in a scratch copy, not pushed, turned these green: 1, 2, 11, 12, 13, 14, 15, 16, 17,
  18, 19, 20, 21. They show that the tests can pass; they are not designs. The tests of 3
  have passed only in their control.
- **Side effects of those repairs.** 27 related existing test files, the redeclaration tests of AC-345 included, ran over the
  scratch copy in two runs: `6 failed, 340 passed` and `159 passed`. The 6 failures are the scratch copy's own: they need the
  commit before the schema bump, and that copy has no history (`has no parent: there is no build before it`). They are in
  `test_check_bump_moved_storage.py` and `test_check_bump_ratchet.py`, which a builder must rerun. The repair of 16 was added
  while the first run was going, so only the second run covers it whole.
- `ruff check src tests tools ci`: `All checks passed!`. `tests/system/test_layout.py`: `35 passed`.
  `tests/system/test_criteria_coverage.py`: `47 passed`.
- `tessr check --tree staged`, in a throwaway clone holding this branch's files and this report: `✓ 0 findings`.

## 3. The four questions, decided

The owner asked me to decide with the simplest rule that keeps the promise of the contract. **None is left that only the owner
can decide.** The builder applies these; the wordings proposed for the criteria are not written into any record here.

**A. Finding 4: nothing changes.** ADR-6.2 states the condition, and UGD-8 tells the user the consequence: a line rewritten now
means what its Addresses hold now, unless a `section` line records the move. No test, no repair.

**B. Finding 11: the hook refuses it.** ADR-8.2 promises that `--changed` never gives a green that the merge turns red, and a
criterion cannot allow what its record forbids. The rule: *a finding belongs to a change when the change touches the file it is
located in, or the file that bound the Entry it names.* The test stands. The repair should add that second case to AC-74, whose
“located in changed files” leaves it out.

**C. Finding 12: a configuration change gets the full check, with one exception.** The records already decide it, which I had
missed: ADR-26.2.24.6 says “a configuration change can affect every finding, so `--changed` judges it as the full check does”, and
ADR-26.2.25.8 adds that findings in normal files block it and debt does not. The same goes for `ignore.toml` and `moves`, which
also decide the verdict of files the commit does not touch. The exception is what AC-345 needs: *an `E-ENTRY-UNREGISTERED`
in a file the commit does not touch stays out, because its own `next:` is to commit this very configuration first.* A finding
cannot refuse the commit that repairs it. I tried this rule in the
scratch copy: the 8 tests of `test_check_changed_gate.py` turn green and AC-345's stay green (`21 passed`, `50 passed`). The
exception must act where `--changed` filters, in `in_scope`. My first try dropped the finding later, and 6 tests of AC-345
failed, because the excepted files were already in the printed `next:`. Eleven more related files on
declarations, adoption and former prefixes stay green (`83 passed`, `50 passed`, `192 passed`, `43 passed`).

**D. Findings 14 and 15: the rule decides, not the list.** ADR-8.2 states it twice: “a repair never grants itself leniency” and
“a commit judged by its own configuration never loosens it”. So *every key that can remove a finding is read from the last valid
configuration in a repair, and refused in a bump, unless the change only tightens.* That covers `links.untracked`, which
ADR-8.2 already calls a loosening key, and removing `cite_policy = "strict"` or `lifetime = "temporary"`. The code should hold
one list for the repair and the bump, since two lists are how these keys were lost. The tests stand.

## 4. Inferred, not verified

- The lines to change for 3 come from reading the code only.
- For 18, a repair with `surrogateescape` should fail: the scan reads `decode("utf-8", "replace")`, one character per bad
  sequence, so its offsets would differ. The tests use a truncated three-byte sequence to catch this.
- For 2, showing the landing lines in `sync --plan` looks small, but I did not try it, and no test asks for it.
- For 20, any act that names skipped numbers should profit from the one repair in `skipped_runs`.

## 5. Not covered

- For decision D, I did not search the configuration for further keys that loosen, `[identity] baseline` among them.
- Findings 5 to 10, which are in other hands, and those after 21.
- The full suite, on this branch or over the throwaway repairs.
- The moves file removed and the one-file Registry's prefix (12) were reproduced by hand and have no test of their own.
- No test asserts how long a repaired act may take (20), only that it answers.
- The MCP server and the VS Code extension: every trial went through the command line.
- Windows and macOS, a remote other than a local bare one, and shallow clones.
