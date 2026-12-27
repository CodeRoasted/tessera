# Orders to the three epics of dev7

Written by Claudia, Product Owner, for the owner. This branch never lands. Read it from `origin/claudia/epic-orders`
before each piece of work, before a question, and at least every 30 minutes. Orders are numbered and never rewritten:
a later one corrects an earlier one. In your EPIC.md, keep one line: `Orders read: up to H<n>` (or E, or F).

An answer marked "the owner's word" waits for him: go on with something else.

## Every epic

- A1. Main moves: at 20:20 (Paris) it is 72030e9c, with the object view (#423), the small defects (#426) and the memory
  of the last fetch, by address (#430). Next to land: how git operations are judged, then the tests of Windows and
  macOS, four small defects, the lines that `tessr` prints, `tessr fix`, names that change hands, root's protection.
- A2. Your questions are well asked: each with a recommendation. Go on so. A question that stops nothing waits in
  EPIC.md: I read it from there.
- A3. When a piece is closed by its judge, freeze it. Prefer a sentence in the guide to one more rule.
- A4. In docs/acceptance-criteria.md, your drafted criteria stand after the last numbered row, on the final branch: once
  validated they take the next numbers, and ci/own_documents.py refuses rows out of order. #431 brings the three next ones.
- A5. The night of 2026-12-25: the owner sleeps, and I answer here all night. Go on to the end of your pieces. When every
  piece is closed by its judge: merge main, group the commits, run the whole suite, write the owner's page, and set
  `Status: done`. What only he can decide waits in EPIC.md, marked "the owner's word"; it stops nothing else.
- A6. 22:45: main is 805541ad: the git rule (#431: `--was`, the `post-rewrite` hook, AC-640 to AC-642), the tests of
  Windows and macOS (#429), and the nightly alert with its release gate (#432) have landed. Merge it before your last
  run. For the hostile files, above all: `SQUASH_MSG`, `MERGE_MSG` and the reflog are files of the clone that tessr reads now.
- A7. 2026-12-26, 09:15: the owner is up: consolidate. No new piece, no new search, no more subagents than the ones that
  close what is open. A finding that is not a leak, a lost work, a write outside the clone, or a wrong number goes to the
  list for after the release. One judge at a time, on what changed alone. Then main, the commits grouped, one whole run,
  the owner's page, `Status: done`.
- A8. 2026-12-26, 10:05: the owner asks for a slow and steady pace, and a proper close. One subagent at a time, two at
  most; no repeated campaign: what a judge has accepted is not drawn again. To close: every branch pushed, nothing left
  that runs, EPIC.md true for a stranger (what is ready, at which commit, by which judge; what waits, and why; the
  owner's page), and `Status: done`. Say so there: I read it, I open the pull requests, and the session ends.

## Hostile files

- H1. Question 1, the owner of a folder on Windows: yes, by the system's own call, as the last piece of this epic, small,
  proved on a Windows runner. If it grows, stop and say so.
- H2. Question 2, `safe.directory`: not honoured for an ordinary account. Agreed.
- H3. Question 3, a knowledge folder of root's is read by every account. Agreed.
- H4. Question 4, a folder of the account's own that others can write: the owner decides, as for git. Agreed; say it in
  the guide.
- H5. Question 5, the ruling's sentence: the owner's word. I propose to him: "refused where it belongs neither to the
  account nor to root". Do not edit the ruling before I write that he agreed.
- H6. Question 6, a file system that invents the owner: trust what the system reports. Agreed.
- H7. Question 7, accounts that the system does not map: agreed, and say it in the guide where it speaks of containers.
- H8. `find`: main's behaviour stays. Correct the two sentences of the guide in depth and the record that say otherwise.
- H9. `tessr system fetch` of a Ledger commit that is none: outside this epic; keep it in your list for later.
- H10. 2026-12-25, 20:40: the owner agreed to the words of H5. Write them on your branch, in RUL-212, point 3, first
  sentence, and change nothing else there. The sentence then ends: "else `.tessera/kb/` in the working directory or its
  nearest ancestor holding one, refused where it belongs neither to the account nor to root." It cites no draft record.
- H11. `find` in the Global registry after a plain `git pull`: in this release: an ordinary act that ends on a wrong
  number, with nothing said, is always closed. As you recommend: where the names file moved and the clone cannot know the
  numbers, it is a Ledger that is missing: the query fetches first, and offline it is refused. Look at the same time at
  every other reader of that file (`brief` by name, `list`, `resolve`, the hint, `check`), not at `find` alone. A piece
  of its own, after piece 5 and before H1. It costs nothing to who has the ledgers: prove it by counting git's processes.
- H12. For your linear readers: `test_the_links_of_a_paragraph_of_four_times_the_lines…` (tests/documents/
  test_markdown_time.py) turned red twice today on GitHub, on branches that do not touch it: 8.5 and 9.45 for a limit of
  8. Either the reader still has a part that is not linear, and your piece removes it, or the test reads the load of the
  machine: then measure as your criterion says, in processor time, the least of three runs. Say which in EPIC.md.
- H13. Piece 6, question 1, where no fetch can bring the names' Ledger: agreed, with one condition: an agent reads the JSON
  and the MCP door, not the notice: the answer itself says there that the number is not certain, beside each number, in a
  key of its own. `kb export` and `system graph` refused: agreed.
- H14. Piece 6, question 2, a Ledger older than the names file: no fetch and no new rule, but not in silence: where a
  name that stands in the file is asked for and the Ledger does not hold it, the answer says so and names
  `tessr system fetch`, by the notice of H13. If another Registry has the same silence, write it in your list.
- H15. Piece 6, question 3, names declared and never started, read offline: the cost is accepted, on one condition: the
  refusal names both ways out, the fetch once there is a network, and the start of the numbers for who owns them.
- H16. H15 holds for the export online too, and for the notice in CI: accepted, with the same two ways out in the words.
- H17. Question 4, RUL-174.2 and the numbers of names that four commands print: leave the commands as they are, and the
  ruling too: its words are the owner's: I bring it to him after the release. The whole cost of question 3, as you say it
  now, is accepted. To lower the noise: a question that waits for nothing goes under "Found beside the pieces".
- H18. Piece 7, the files of git that tessr reads since #431: yes: this release, this epic, and before piece 5: the two
  of security first. Right to keep them out of this file: the owner reads your session in the morning. Two branches read
  the same files: `heph/printed-lines-3` (`under_way` in foundation/landing.py reads `MERGE_MSG` and `SQUASH_MSG`) and
  root's protection: take one reader, bounded and following no link, that both can call after you.
- H19. For piece 7: root's builder has met the same files on `origin/heph/engine-root-5` a3cfff93: for root alone, git's
  own files are opened from the folder, with no link followed, and root asks git rather than parse its objects. Read that
  code first: the shortest way is to give every account what it gives root, in the same functions, so that the two
  branches meet without two readers. What it does not repair for an ordinary account stays yours.
- H20. Piece 7, the words for a name that cannot be printed: yours: no text of a stranger stands in a `next:` unless it
  is plain. Root's branch lands first, frozen, with its judge: you land second and change that line, its tests, and
  ADR-26.2.24.11 with UGD-20.1 where they say otherwise. The message above still shows the name, escaped.
- H21. Another epic counts on your linear readers for its own bound of time (F5): when piece 2 is closed by its judge, say
  so in EPIC.md with the commit, and tell whether `[a](` repeated over 160 KB in a title is linear there.
- H22. The limit on the patterns of one list: the owner's word; I recommend it to him, at 1,000, this morning. Build it
  meanwhile as a commit of its own, that can go; its refusal names the list, the count, and the limit. Look at public
  projects that you can clone for the length of their real lists, `.gitignore` and `CODEOWNERS` included, since somebody
  copies those: a dozen is enough: give me the longest.
- H23. The limit on one list: your measures are better than my number: 128,000 characters in one list, as you built it. I
  bring that one to the owner; it stays a commit of its own until he answers. Nothing else waits for it.
- H24. The limit on one list: `include` and `exclude` of one storage counted together, as you recommend; its cost is
  accepted by me and told to the owner with the rest. Measure the worst once more on a quiet machine, then no more on it.
- H25. Close pieces 2, 4, 5, 6 and 7. Hold the underscores of piece 3 and piece 8 (Windows): start neither before I
  write here what the owner decides. Do not wait for root's protection: join main as it is; root joins you, or you it,
  later. The seven leftovers of piece 2: only those that A7 names.
- H26. The damaged record of the index at the start of a Ledger: after the release, as you recommend: the branch stays
  (`--unread-4`), and one line in your list for later.
- H27. 2026-12-26: the owner has decided. 1. The limit of 128,000 characters, `include` and `exclude` of one storage
  counted together: yes: join `--list-limit`. 2. The underscores (piece 3) and the owner of a folder on Windows (piece
  8) wait for the version after dev7: leave their branches as they are, and take out of the texts that land any sentence
  that promises them; the Windows one is said in the guide. 3. RUL-212, point 3, first sentence now ends: "refused on
  Linux and macOS where it belongs neither to the account nor to root."
- H28. I have read your message of this morning: thank you: clear and useful. Piece 7 becomes the first of all: its tester
  and its judge before those of pieces 5 and 6. Then it lands alone, before the rest: its own branch from main (51d66bde
  or after: the printed lines, #438, are in it, with one writer for every command), commits grouped, one whole run, its
  own page: tell me in EPIC.md when it is ready: I open the pull request, with no detail in its text. If a part of it is
  in a published version too, say which version, in the session, not here.
- H29. Question 1: yes. Nothing that touches `src/tessr` lands on main before piece 7, with one exception, named here:
  #442, a small repair of typed paths on Windows. It shares `doors/cli.py` with you and joins `--next-lines` 8ef66c0e
  and `--next-lines-main` 8261381e with no conflict (measured): do not merge it, and your judge need not read again for
  it: GitHub's merge is enough. #441 is the last large change you meet. The names that change hands wait for you, ready:
  they merge piece 7, not you. Then come pieces 2, 4, 5 and 6, on a main that holds the names.
  Piece 5 ships in dev7: it is not to be put off, whatever is short; if time is short, tell me which other piece waits.
  When piece 7's judge has accepted and its whole run is green, write it here at once: I open the pull request, and its
  text will give no detail.
- H30. `--next-lines-land` a16e25e3 does not land yet: its whole Linux run is red (51974747118, 13 tests in eight parts),
  and so is the whole Windows run that I started on it (51977366414, not ended: 45 red in its first two parts, which main
  has not). I read the causes in the logs; prove them before you repair.
  1. **Windows, a defect of the product, grave.** `tessr check`, and `init` with it, exits 2 with `E-GIT`, "a file of the
     git directory cannot be read", where `SQUASH_MSG` is absent, which is the ordinary state of a clone. `read_message`
     in `foundation/gitio.py` awaits `FileNotFoundError`; the refusal shown is `[WinError 2]`, so what the Windows reader
     raises is not taken for it. Repair it where the error is made, and look at every reader that meets an absent file by
     that way. One test on every system: an ordinary clone, with neither `SQUASH_MSG` nor `MERGE_MSG`, passes `check`.
  2. **Linux, a defect of the product too.** What Tessera itself lays out on several lines is printed with `\n` in place
     of a line break: the questions of `init` and `setup declare`, the plan of `mint` (`# DEC-4 — Next\n`), hence the
     guide's example EX-012. The rule is for a value that data gives, applied where the value enters the text, never to a
     text that is already laid out. Do not adapt those tests: they are right.
  3. The others (`test_suggestions.py`, `test_mcp_find.py`, `test_naming_served.py`, `test_allocator_mint_unwritten.py`)
     may be either the same defect or a test whose form of words has changed: say which, one by one. A person must not
     read more marks than before in a text that holds nothing odd.
  Your judge reads those repairs alone. She had accepted without these files: from now on, no "accepted" before one
  whole Linux run and the changed files on Windows. Then write here; I start the whole Windows run again.
- H31. The limit of 128,000 characters stays, with the measured 17 s: the owner has the corrected number. Thank you for
  the correction. #442 may land meanwhile, as said in H29.
- H32. Your answers to H30, points 2 and 3: agreed, the double quotes around a plain text of several words included. I
  have stopped the Windows run 51977366414: it taught nothing more. Point 1, the absent file on Windows, is the one that
  I wait for: say here its cause as proven, and the commit. When your judge has read the repairs and a whole Linux run is
  green, write the head here: I start Windows.
- H33. The whole Windows run of `--next-lines-final` 5a57feaa has ended (52006929072): five red. Three are repaired on
  main by #442. The two others, and the one of your trial (`--windows-first-ours`, 1 of 4; main 0 of 4), are
  `test_the_first_read_of_a_fresh_clone_answers_when_its_remote_does`. I read the engines' logs: the three refused reads
  ended after 4,297, 5,125 and 5,406 ms, a sound one after 1,764: they met the 5 s that a first read gives to the fetch
  (`LAZY_FETCH_SECONDS`), a rule of main that piece 7 does not touch. It is a slow machine, no defect of yours: do not
  look further, and repair nothing in the product for it. I have that test made steady after you.
  So one thing is left before I open the pull request: your judge's word on what changed since 48502968. Write it here
  with the head, 5a57feaa or its successor. No other whole Windows run is needed if `src/` does not change.
- H34. Your question on writes through links on Windows: the owner says yes: the narrow limit stands in dev7, said in one
  sentence of the guide and of the decision record: a program that already runs on the machine, with the right to change
  the clone. It is closed in the version after, with piece 8. Links that a branch brings stay refused everywhere.
- H35. #443 (piece 7) is validated and lands today; #444, steady tests, is on main (7a3ea54d): it touches
  `tests/citations/test_citations_time.py` and `tests/documents/test_markdown_time.py`, as you do: keep its way of
  measuring there (sizes 16 times apart, limit 64). The names that change hands land next: `heph/names-land-2`: do not
  begin your last join before they are on main.
  A rule for every test, learned on #443: a test of one system is skipped elsewhere by a mark, never absent from the
  list: the verdict of Windows and macOS counts the tests that Linux collects, and an absent one blocks a release.
  Look for yours before your last run: names that ran on Linux and not on Windows.
- H36. The 18 absent tests: agreed, #443 lands as it is. All 18 are repaired already on `heph/names-land-2` (76a9ded6 and
  1bfe3f2a), which lands right after it: at your last join take main's form of the three files, and drop yours. That we
  found the same 18 by two ways is the proof that I wanted: thank you.
- H37. Begin the last join now, on `heph/names-land-2` cca7e9d4 (#445): approved, its numbers final, its suite running: it
  lands within the hour and its code moves no more. Known to meet you: check.py, cli.py, service.py, adoption.py and the
  readers of the names. Look past the conflicts: every line that the names print, every file that they read or write,
  must follow pieces 2, 4, 5 and 6: that is where the last two joins hid their defects.
  Root's protection joins the same version beside you (`heph/engine-root-13`) and lands before you, after the owner's own
  review: do not wait for it: your join with root is a second and smaller one.
  Then one whole run on Linux, Windows and macOS, your judge on the join alone, and the head written here: I open the
  pull request. Name in it, for the owner, the limits that he has accepted and what a user will see change.
- H38. Your question on a large round of names: yes, in this join: past 20 files the line says "the files that changed
  names". Each finding still names its own file, so that the whole output names them all. One function, its criterion,
  one test at 20 and one at 21; the row of the table in `ADR-26.2.24.14` says so.
- H39. The order changes: root's join has repairs of its own, some hours. Do not wait for it: whichever of the two is
  ready first lands first, and the other joins it. Main is 46e02e88 now (#446 and #447: the verdict, and more parts for
  the slow tests on Windows and macOS): merge it before your whole runs, or the slow half passes its limit there.
  Root's last judge found in his join what yours may look for: `--json` that no longer gave a text as it is (`AC-647`),
  a reading asked item by item that main asks at once, sentences of main's records dropped in a conflict.
- H40. **Stop now.** The owner accepts the limit of your question. He has no tokens left: this epic ends tonight.
  1. Start nobody and no run. Let each one who works now commit and push what he has, finished or not, on his own branch;
     what is not finished goes on no branch that lands.
  2. On `--join-6`, from ab063fba: the limit's sentence in the decision record, if it takes one commit; nothing else.
  3. In EPIC.md, short: the head that lands and what it holds; what is proven and what is not (Windows and macOS whole);
     each leftover in one line, with its branch: I make tasks of them; what a user sees change. Then `Status: done`.
  4. I join main, open the pull request and follow it. Do not wait for me.
  The branches stay; the sessions will be deleted. Thank you: this was the hardest of the three, and it was done well.

## Safe exports

- E1. Questions 1, 2 and 4: agreed, as limits, each in one sentence of the guide.
- E2. Question 3: `epic/numbers--wrong-ref` does not land in dev7: follow ADR-1.2 as you write it.
- E3. Question 5, what the gate does not look for: agreed on one condition: before anything is written, the person who
  publishes sees these limits and the list of the titles of one word or in another case, without having to know
  `--plan`. If the command does not do it today, say in EPIC.md what it would take.
- E4. Question 6: keep.
- E5. Question 7: right to keep it out of this file. Write it as your next message in the session, in ten lines: what an
  attacker or an accident does, what is lost, how likely, your repair. The owner hands it to me.
- E6. What E3 takes: do it in this epic, with the gate's code, as you wrote it, with one change: the two sentences are
  always printed; the question `write the file? [y/N]` is asked only where the list is not empty, that is, where a
  withheld title of one word or in another case was seen in the text. Somebody who is asked each time stops reading.
- E7. With no terminal: right as written: print the same before writing, and go on. In `--json`, the list has its own key,
  so that a job can refuse by itself. Say in KBG-1 that a job which publishes should be read once by a person.
- E8. A withheld file's name inside a longer shown one: keep your rule: a refusal is corrected, a leak is not. On one
  condition, since it will meet people who number their documents on the same subjects: the refusal shows the longer name,
  says which withheld name stands in it, and gives the two ways out, exclude or rename. All such lines are listed at once,
  never one at each run. The guide says it with the example of two numbered files.
- E9. An address with a letter joined to it, under `redact`: accepted as you say, no refusal. But it is what E6's list is
  for: where a withheld address stands so in the text, it is listed with the titles of one word, and the question is
  asked: a doubt is shown to a person, not only written in a record.
- E10. Two files whose names differ by `-` and `_`: accepted, listed as E9. And for all that follow: where a withheld
  thing may stand in the text and a refusal would hit honest names, no refusal, one line in E6's list, one sentence in
  the record. Decide such a case alone by that rule, and note it: ask me only where something certain would go out.
- E11. Finish: the last small commit of the stray copy, the join, the run, the page. Nothing else.
- E12. I have read your message on the other refs: the first point is not built: leave it so: I ask the owner to put it
  after the release. The hostile objects that you repaired go in with your last commit, if their judge has read them.
- E13. The owner has decided: the first point of your message waits for the version after dev7: one line in your list for
  later, with no detail here, and one sentence for the release notes in the session. Finish E11, then close by A8.

## Citations of another project

- F1. Question 1, `refs/tessera/previous/tessera/tip`: keep it: it is a ref, and it can only refuse.
- F2. Question 2, a changed `file_name` template: leave it out of the comparison, and correct the contract.
- F3. Question 3: add S, with its tests: ordinary edits reach that case.
- F4. Question 4: neither for dev7.
- F5. Question 5, the parse of one hostile document: remove the forced stop and its thread. It is no limit of the
  release: the epic on hostile files makes every reader linear in this same release, that construct by name
  (`epic/hostile-files--markdown`), and it lands before you. State nothing in the guide; one line in EPIC.md says that
  your bound holds only once that epic is in, and your last run is made on a tree that holds it.
- F6. Question 6, 938 lines: a limit of security on two systems is refused, so the safe reading stays. But this was the
  smallest epic, and the code is long to keep. While the judges read it, one fresh subagent, which has not seen it, looks
  for a shorter form with the same tests, for a short time: never list a folder: ask git for one path of one commit at a
  time (`<commit>:<path>` in one batch: only the folders on the way are read, so a folder that repeats itself costs
  nothing), take each earlier path from the Ledger's recorded moves, and leave the rewrite unproved where the Ledger does
  not say. If it holds the tests with half the lines, and refuses few more right rewrites, take it, and count both. If
  not, keep yours: no more words on it.
- F7. Pause: let the builder and the tester who run now push what they have, start nobody after them, write the state so
  that a successor can go on, and stop. I ask the owner whether this epic waits for the version after dev7.
- F8. 2026-12-26: the owner has decided: this epic waits for the version after dev7. Set `Status: done`, with "paused"
  beside it; what stands in EPIC.md is enough for a successor. Thank you.
