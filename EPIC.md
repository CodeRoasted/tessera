Status: done

Orders read: up to H40 and A8

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

Closed at the word of H40, 2026-12-27 21:30 UTC. Nobody of this epic is at work. How each piece was made and judged is in
the history of this file. The short branch names here begin with `epic/hostile-files`.

## The head that lands

**`--rest`, 55962693**: four commits on main 46e02e88, which it joins with no conflict: the record, the product, the tests,
and the owner's yes to the last limit. `--join-6`, 4432683b, has the same tree and this epic's whole history, but holds an old
`EPIC.md`: land `--rest`. Piece 7 landed before it (#443).

It holds piece 2 (linear readers, depth, digits, one bad file), piece 4 (the knowledge folder), piece 5 (writes through
links), piece 6 (the names file ahead of its Ledger), the limit on lists of patterns, and their join with the names that
change hands (#445). The numbers wait for the owner: `tessr draft stop --plan` there would give `ADR-40` and `AC-651` to
`AC-662`, digest 1c7a6e1e7dc63cec; ask it again after main is joined.

**Before the merge**: eight tests are red there on Windows. Six are mended on `--rest-tests`, 6d43fb77; see the leftovers.

## Page for the owner

**What a user gains.**
- No small file that we know of stops or holds `tessr`. One nested a thousand levels deep, a number of five thousand
  digits or a line of forty thousand brackets used to end a command, or to hold it for more than a minute. Each is read in
  a time that grows with its size, or refused at its line.
- One bad file costs one answer, not all. Where an old version of a file cannot be read, Tessera names it and answers as
  if that version were not there.
- A link that a branch puts in the place of a folder leads no write out of the clone. A file is written whole or not at
  all, and a `registry move` that fails puts the files back.
- A knowledge folder is not read through a link that git brought, nor, on Linux and macOS, from another account.
- A clone whose names file is ahead of its Ledger fetches first, and offline it says so: no wrong number.

**What a user sees change.**
- `check` refuses a markdown file nested past 32 levels, or that holds a NUL byte.
- A list of patterns longer than 128,000 characters is refused.
- A registry whose folder is a link is refused; the next line names the folder to declare.
- A notice, `unread`, names a version that could not be read.
- Where more than 20 files change names in one round, a line says "the files that changed names".

**Limits that the owner accepted.**
- On Windows, a program that already runs on the machine can swap a folder for a link at the instant of a write (H34).
- Where a merge commit's own version of a document cannot be read and its two sides give it different names, a branch that
  exchanges that document can pass `check` with a notice alone, and main turn red once it lands (H40). We know of no file
  that makes it so today.
- A list of patterns at the limit can take 16.6 s (H31). The underscores and the owner of a folder on Windows come after
  dev7 (H27).

**What is proven.**
- Linux, the whole suite, on 6095acb8, which is 55962693 but for one sentence of the record: 19,228 passed, none failed
  ([52166300860](https://github.com/CodeRoasted/tessera/actions/runs/52166300860)).
- The judge, who wrote none of it, read the product as it lands and refused nothing more but the limit above. He went
  through some thousands of histories drawn by chance. On a healthy repository its answers are main's, with no more git
  processes but one for a `mint` of a name or of a row and a few for the plan of a `registry move`.

**What is not proven.**
- **Windows, whole** ([52166303020](https://github.com/CodeRoasted/tessera/actions/runs/52166303020)): when this was written, 14 of 19 parts had
  ended: 8 green, 5 red with the eight tests below, and part 4 lost its machine before any test: start it again.
- **macOS, whole** ([52166305141](https://github.com/CodeRoasted/tessera/actions/runs/52166305141)): two parts had begun, none had ended.
- **The judge's formal "accepted"**: he was stopped in his last reading, before the three systems had answered.
- The editor by hand; a folder swapped during a write on Windows.

**First open risk.** Versions that cannot be read, together with names that change hands. The judge found a fault there in
each of his first readings. A test now draws such histories by chance. He calls the linear part sound, the part at merge
commits fragile: nobody should add to it without a simpler rule.

## Leftovers of the last day, one task each

- **Six tests red on Windows, mended** on `--rest-tests` (6d43fb77): `test_cli_printed_during_a_merge.py` (4),
  `test_cli_squash_text.py` (1), `test_ledger_costs.py` (1). They passed on Windows three times of three
  ([52171622994](https://github.com/CodeRoasted/tessera/actions/runs/52171622994)). They only expected quotes round `C:/…`, or one git process fewer.
- **Two tests red on Windows, not settled**, both in `test_cli_linked_files_verdict_2.py`, on hooks folders that
  `core.hooksPath` spells with `..` past a link. `--rest-tests` skips the first there and has a new test that is red too.
  Nothing was written outside the clone. But `tessr setup hooks` writes in the folder that Windows reads there, and git ran
  the hook of the other one: Tessera says that its hooks stand, and git does not run them. Only a person's own git
  configuration spells it so. A refusal of such a path on Windows would do. Whether main does it too was not tried.
- **One sentence of the record is false**, in section 2.5 of `ADR-draft-32c1f8-13` and in `AC-draft-32c1f8-5`: that the
  notice of the changed titles is sure where only the version that fails could tell an exchange. The judge saw it missing
  in 9 of his 13 cases.
- **Two parts of `trees.versions_before` are held by no test**, by the judge's last trials: the filter of the older side,
  and `--full-history`.
- **A simpler rule at a merge commit**: the attempt to ask in place of choosing a side is on `--join-6-merges` (fab32171),
  not joined: it leaves other cases and refuses more honest work.
- **Six leftovers of piece 2**, built, not judged, on `--unread-4` (f98dfae0).
- **Piece 3, the underscores**: tests on `--underscore-tests` (6fc34e2b), contract on `--underscore-contract` (e3d89163).
- **Piece 8, the owner of a folder on Windows**: its contract is in section 2.9 of the record; nothing is built.
- **The join with root's protection** (`heph/engine-root-13`): whichever lands second joins the first (H39).

## Found beside the pieces, for after the release

- When an older version cannot be read, all is judged as if it were not there (AC-draft-32c1f8-5): `check` can then show no
  finding for an Entry whose row is gone, or for a line whose section changed since that version alone. It names the version.
- An odd knowledge file that Tessera accepts can still end one command (the hint, `status` of its registry, `brief`,
  `kb verify`), against AC-draft-32c1f8-15: it stops no `tessr check`. Some small files still cost the engine's load, or
  `find`, the square of their size. Main has both.
- A knowledge file named through a relative link, below a folder closed to the account and outside git, is refused as a
  link of a working tree; main reads it. What the system does not tell counts as a tree.
- A damaged record of the index at the start of a Ledger: Tessera refuses and offers to move the horizon past a sound old
  file, with a warning; the repair is on `--unread-4`, not judged (H26).
- Names whose Ledger was never created, in a clone where `policy.draft` is "all" and no name is drafted: the graph and
  `kb export` are refused, and the way out that is printed does not end the state. Main serves them, numbers uncertain.
- `tessr setup detect` writes some exclusions of a storage one file at a time: some 3,200 of them, computed at 40
  characters each, would reach the limit on lists. A pattern such as `**/README.md` would do.
- `registry move`: when a move is stopped while another program swaps its folders, a file left behind can be said to be
  nowhere though it is in the working tree. Very many files flagged in the index could exceed the length of a command.
- `sync` can answer `E-ENGINE-INTERNAL` when a folder is swapped while it reads. Main does it as often.
- A folder that stands where git keeps the text of a squash leaves a file open in the engine at each command. Only somebody
  who writes in `.git` can put one there. A repair of a few lines, to come with the pieces that follow.
- `setup declare` stops where a file that states a number twice given has a line break in its name and another file is
  chosen; the answer `neither` works. `init --plan` ends in an internal error on a folder with such a name.
- A document mended and renamed in one commit, whose version on the Default branch cannot be read: the refusal's first
  way out brings that version back beside the new file; its second, the `relink` line, is the right one.
- Each file whose version at the Default branch's tip cannot be read costs a `check` about ten git processes.
- A number given by a branch that has not landed, at a place whose file main deleted: the refusal does not say the true
  way out, to wait for that branch and merge main. Main answers so too.
- Two lines still grow with the number of documents: the commands that put a whole round of names back, and the list of
  the unbound entries.
- `registry move` killed in the middle leaves half a move and the kept copies of the files, `.<name>.old.….tmp`, which
  nothing removes later; a second move is refused until the files are restored from git. Main leaves half a move too.
- Six leftovers of piece 2 are built and pushed on `--unread-4`, not run whole, not judged: a control character in a
  value of the configuration; the advice on an Entry whose history could not be read; no index deleted for an older
  version that fails; an old citation of a heading past 255 characters, told so and offered the cut address; `adopt
  --plan` refused where `adopt` is; the ids of failing versions given to git by its standard input.
- Every other Registry has the silence of H14. With an Entry landed that the clone's older Ledger does not hold, `find`,
  `status <key>` and the MCP door's `list` leave it out, exit 0, and say nothing. `brief` and `resolve` name the fetch.
- A knowledge file whose member stays under the limit of 256 MB is read whole into memory, about 1 GB at the worst.
- ADR-22.2.5 says that `cites` and `citers` take a declared name. They take an id only: `cites` refuses the name, and
  `citers` answers nothing. The record or the commands should change.
- A commit whose false date is not in the future can still silence the notice after a `git reset`. To close it would
  cost a git process at ordinary commits, which AC-642 forbids.
- A provisional mint into a folder that the account cannot write to ends in `E-ENGINE-INTERNAL`. Read in the code of main
  too, not run there.
- A label syntax that writes a literal digit beside a number field, such as `{label}1{n:02}`, is still read in time that
  grows as the square of a heading. It takes a small matcher, 40 to 60 lines, or a rule that refuses such a syntax.
- The text that an adoption prints in the terminal still grows as the square: up to 50 lines for each name, each whole.
  Its JSON is linear.
- On a slow machine, `tessr system engine stop` can say stopped while a second engine, asked for when the first did not
  answer in 2 s, is on its way and then serves. Main does it; the harness of clones already waits for it.
- Where `.tessera` is a link to a folder of the clone, a drafted act and three other places print `.tessera/moves`, and
  not the true path. Main does it. The file is written at the right place.
- An ordinary file that stands where the folder of a new document should be: `mint`, `sync` and `draft stop` spend a
  number, then refuse. Main does it.
- `registry move` still moves a submodule that stands in a storage by `git mv`, since `.gitmodules` must follow: a folder
  swapped for a link at that instant is not covered there.
- `tessr mint` of a name such as `__init__` writes a table cell that is not escaped. It reads back as `init`, and
  `check` refuses it.
- `tessr system fetch` of a Ledger commit that is none exits 0 and prints `ledger unchanged`; `check`, `brief` and
  `mint` then refuse, and no number is lost. ADR-34 says that any command that fetches refuses it. The row or the
  command should change.

## Decisions to keep

- The answers of the Product Owner, H1 to H40, are in her file, `EPIC-ORDERS.md` on `claudia/epic-orders`.
- Tests run as an ordinary account, never as root, since root has rules of its own in the product.
- A rename's need of a `relink` line is asked of the commits as git holds them: the one question on versions that takes no
  step back.
