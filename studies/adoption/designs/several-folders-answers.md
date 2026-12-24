# Answers to the review of several folders

"Record" is `ADR-draft-7a1c9d-1`; "2.6" is its section; a bare number, "12", is the criterion `AC-draft-7a1c9d-12`.

| Point | Answer | Where |
|---|---|---|
| B1 | Followed. The act that grants next (`mint`, `adopt`, the hook, `sync`) reads the new places first, and writes deleted numbers and the raised counter in its own Ledger commit. The Ledger records the reach read, so it costs one history read for the team at each change: git takes 0.8 s for k8s-keps. **Not a refusal until a command is run**, which you offer as one way: the act can do it, and nothing is left to remember. **One case stays**: a clone that has not fetched the widening; the design's first lines say it | Record 2.8, 3; criterion 12; design, first lines, 3, 5 |
| B2 | Followed. A path belongs to the Registry that holds it; if none does, to the deepest storage path, then key order. A folder serves every Registry; a `draft` line follows its id's prefix | Record 2.6; 13, run in both key orders; defects, D3 |
| B3 | Followed. A file one Registry holds gets no finding, notice or proposal from another | Record 2.6; 13 |
| B4 | Followed. `exclude` and `include` gain `sig-node/`; the `citations` lists and `links.untracked` stay; no file moves | Record 2.7; 9 |
| B5 | Followed. One rule: a path rendered for an existing file keeps its folder. A file from outside has none, so its `next:` asks | Record 2.1; 14 |
| R1 | Followed. The case is said to be newly refused, with what its owner does | Record 2.6; 8; design, 7; defects, D5 |
| R2 | Followed, by your second way: a draft of one is never a candidate of another. S3 on draft names would refuse `{title}-{n}.md` beside anything | Record 2.3; 13 |
| R3 | Followed. S8 and S14 ask the question of S3, one refused pair each | Record 2.6; 8 |
| R4 | Followed. The table is complete. The false quotation of ADR-2.2 is replaced: what changes there is the Ledger's records | Design, 7 |
| R5 | Followed. The `next:` starts with `name the folder:` | 5 |
| R6 | Followed. An Entry's own directory is what the template names after the mark | Record 2.1; 7 |
| R7 | **Followed in part.** The `next:` that undoes the mark goes. The refusal stays: lifted, the first mint would grant 1 beside unregistered `ADR-4` and `ADR-7`, and the fourth would grant 4. Its `next:` becomes `tessr adopt docs/adr` | Record 2.1; 3 |
| R8 | Followed. "Below the storage path"; an excluded folder makes the sync refuse before any grant | Record 2.3; 6 |
| R9 | Followed. Every component is compared, under case folding and NFC; a file, a link and a name that is not portable are `E-MINT-FOLDER`. An Entry's own directory is accepted: ms-terminal keeps three specs in one | Record 2.2; 5 |
| R10 | Followed. The bullet is a criterion of its own, which waits. No piece owns defect 1: the lead must name one | 15; 4; design, 6; defects |
| R11 | Followed. 200 bound entries, exit 0 on both | 11 |
| M1 | Followed: four moves | Design, 3 |
| M2 | Followed. The record says what S3 does not see | Record 2.6, 3 |
| M3 | Followed. Said; defect 4 should be repaired before ms-terminal adopts | Design, 4 |
| M4 | Followed. 200 small pairs against a search of every path, with the bound on its length and why it is enough | 8 |
| M5 | Followed. The number that would be granted, tested again after a lost race; nothing is granted when it is left out | Record 2.2; 5 |
| M6 | Followed, in a file of this piece. `defects.md` is not this piece's to change | Defects, D1 to D5 |

**Each criterion fails on a build that does nothing.** 2 to 7, 9, 11, 12, 14 and 15 need a template with `**/`, which today's
build refuses (T5). 8 and 13 need two storages at one path, which it refuses (S3).

## The tester's four sentences

All four were wrong, and are corrected. **No test has to change**: each already tests what the sentence now says.

| Criterion | Now | Tests |
|---|---|---|
| 2 | A `README.md` in a folder that is padded, or states 0, is no candidate and `check` is silent, as on main. `E-FORM-NAME` is for a file numbered itself. The record states this limit (2.1) | `test_template_any_folder.py`, as it stands. It could also assert the silence of `check` |
| 5 | `--in` without the mark is refused as before: `E-CLI-USAGE` with a Global registry, `E-MINT-REGISTRY` without (record 2.2), so 11 holds | `test_allocator_folder.py`, as it stands. It could add the case without `[global]` |
| 8 | The rule is read in the defect that the validation returns; no output prints it | `test_config_shared_storage.py`, as it stands |
| 14 | Each refusal names its template, and `candidates = "all"` where it needs it | `test_adoption_several_folders.py`, as it stands |

## The judge's reserves

Settled on paper. Nothing is built: `several-folders.md`, section 11, says what is left.

| Reserve | Decision | Where |
|---|---|---|
| 1, a number that only excluded files state | A mint skips it while the file stands. **The counter is not raised**, your first way: a dated name that is left out would spend millions of numbers for good | Record 2.1, 2.5; 16; D6 |
| 2, "read once" | False, corrected. A reach is replaced only from a Default branch that descends from the one it was read at | Record 2.8; 19 |
| 3, a branch cut before the widening | A grant there is refused before any number, `E-ALLOC-BEHIND`, `next: git merge origin/main`; `check` says the same | Record 2.9; 17 |
| 4, the dead end | The refusal names the pattern and the number; where the pattern bars every folder, the `next:` takes it out | Record 2.2; 18 |
| 5, "both would hold" | False words, corrected. The `next:` drops the mark | Record 2.6; 18; design, 2 |
| 6, texts | Corrected in the record and in criterion 3; the messages are listed for who lands it | Record 2.1, 2.8; 3; design, 11 |
| 7, tests; 8, conflicts | Listed, one test for each survivor | Design, 11 |
| Defect 1, case (b) | Added | 15 |

This replaces two older answers: to R7, since a first mint adopts such files and is not refused; to B1, "for the team at each change".
