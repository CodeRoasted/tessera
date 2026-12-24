# Review of the knowledge: one numbering over several folders

Read: the design, `ADR-draft-7a1c9d-1`, `AC-draft-7a1c9d-2` to `AC-draft-7a1c9d-11`, at `d0c390bf`. **V**: run on 2026-12-23
with the `tessr` on `PATH` (build 3a7544fe983f), in throwaway repositories with a local bare remote. **R**: read in the
code of this branch, not run. No build reads `**/`, so what the mark itself does is R.

**Verdict: the mark, `--in` and the exact S3 stand. Widening and shared folders are not decided. Five points block.**

## 1. Points that block

| # | The sentence | What it meets | What settles it |
|---|---|---|---|
| B1 | "The promise is kept, and reaches further"; `ADR-draft-7a1c9d-1.2.7`, widening | **Widening can give a number twice.** ADR-5.2 reads the numbers that history removed only when the Ledger is created. V (1): a Registry whose path is changed to a folder where 2 was deleted mints `KEP-2` again. V (2): a mint takes a number that an unregistered file of the Default branch states. After a widening, every numbered file of the new folders is in that state | Say it in the first lines. Decide: the landing of a widening records the numbers that the new folders state and removed, or a mint is refused until it is done. A criterion with `sig-a/5-five` present and `sig-a/6-six` deleted, counter at 4 |
| B2 | `ADR-draft-7a1c9d-1.2.6`: two storages "are accepted, equal or nested" | **A path is given to the first Registry whose folder contains it**, in key order: `owning_registry` (`src/tessr/registries/adoption.py`), and `lined` (`src/tessr/registries/drafts.py`, R). V (3), nested, on main today: `check` prints `tessr adopt docs/sub/2-s.md`, which is refused `E-ADOPT-OUTSIDE` with a `next:` that moves the file into the other Registry; obeyed, it becomes `AA-2`. In one shared folder this meets every file of the second key, `rules` in stylecop, and `tessr adopt documentation` adopts for one Registry only | Decide which Registry a file, a folder and a `draft` line belong to. Criteria that run `init`, `adopt` of a file and of the folder, a mint, a draft and `check` on two registries in one folder: `AC-draft-7a1c9d-8` runs `setup validate` alone |
| B3 | The same, and "a number that two folders state" | **The name notice of ADR-5.2 offers one Registry's record to the other.** V (4): `adr-{n}-{title}.md` notices `0002-two.md`, `next: git mv docs/0002-two.md docs/adr-2-two.md && tessr adopt …`. `numbered_off_template` rests in words on the old S3: "rule S3 lets no storage hold a file at the depth…". The new rule accepts `{n:04}-{title}.md` beside it | A file that another Registry holds gets neither the notice nor `E-FORM-NAME` for its prefix. A criterion |
| B4 | `ADR-draft-7a1c9d-1.2.7`: it "moves no file that the new storage already names"; `AC-draft-7a1c9d-9`: "prints the diff of `path` and `file_name`" | **The lists that go with the path.** `storage.exclude` and `include` are relative to `path`, and `registry move` rewrites each `citations` pattern below the old path. V (5): `--path keps` turns `keps/sig-node/9-old/**` into `keps/9-old/**`, and leaves `exclude = ["9-old/**"]`. With no file moved, both then match nothing. An excluded file becomes a candidate. The files that are not entries (`pic.txt`) are moved to `keps/1-one/` | Decide: `exclude` and `include` gain `sig-node/`, the `citations` lists stay, and no file below the old path moves. Put one of each in the fixture |
| B5 | `ADR-draft-7a1c9d-1.2.1` to 2.4 say where a mint and a draft write | **Every other rendering has no folder** (R). `Registry.entry_path` and `render_text` give a path at the storage path. They serve the `next:` of `E-ADOPT-NAME-NUMBER`, `E-FORM-NAME` and `E-ADOPT-OUTSIDE`, the `rename:` lines of `setup detect`, and `registry move --template` from one marked template to another. Each would take a file out of its group: `git mv keps/sig-a/x keps/x` | One sentence: a rendering for a file that exists keeps its folder. One criterion over these five |

## 2. Points to repair

| # | The sentence | What it meets | What settles it |
|---|---|---|---|
| R1 | "Every configuration that the earlier rule accepted is accepted"; design, section 7: "S3 only lifts refusals" | False. V (6): `docs`, `"named"`, `include = ["sub/notes.md"]`, beside `docs/sub` is `valid` today, and the file is a finding of both registries. The new rule refuses it, rightly | Say that this one case is newly refused, and what its owner does. Add it to `AC-draft-7a1c9d-8` |
| R2 | "No path can be a candidate of two registries" | A draft is no candidate (ADR-5.2), so S3 does not see it. `SA{n:04}.md` and `{title}-{n}.md` share no path and are accepted, and `SA-draft-7a1c9d-1.md` is number 1 of the second (R) | S3 also compares each Registry's draft names, or a draft of one is never a candidate of another |
| R3 | S3 alone is rewritten | S8 and S14 (UGD-15.8) read the same function, by the first component of the template, which the mark removes. V: `docs/lex-1.md` in `[global] files` beside `adr` at `.` is valid. Under `**/{title}-{n}.md` it is an Entry's file too | State both rules under the mark, with one refused pair each |
| R4 | Design, section 7, the texts that change | Missing: ADR-5.2, "two storages at one path stay refused, as today", and its first-component rule; ADR-5.2, "where the template names files", which has no depth under the mark; UGD-21.14.9, `in` elsewhere is `E-CLI-USAGE`; UGD-16.1.3; AC-465, "one folder holds one Registry"; UC-1.18, "Each folder of documents is a Registry of its own". The sentence it cites from ADR-2.2 is not there: a search for `<Provisional id>.md` finds only the draft record | Complete the table |
| R5 | `AC-draft-7a1c9d-5`: the `next:` is `tessr mint keps "Pod widget" --in <folder>` | AC-39: a `next:` that starts with a command holds no placeholder and runs pasted whole | Start with prose: `name the folder: tessr mint … --in <folder>` |
| R6 | "An Entry moved to another folder"; UGD-7.1.16.3 | "That Entry's directory" is read from the `/` of a Locator (`entry_origins` in `check.py`, `moves` in `move.py`, R). Under `**/{n}.md`, `sig-a` would pass for the directory of `sig-a/7.md`, and its neighbours would follow it | Define an Entry's own directory: the part of the Locator that the template names after the mark |
| R7 | Nothing | `E-MINT-NUMBERING` compares a file's folder with the storage path (`_numbered_elsewhere`). V (7): with `ADR-4.md` and `ADR-7.md` in `docs/adr/a`, the first mint is refused, `next: tessr registry move adr --path docs/adr/a …`, which undoes the mark. `AC-draft-7a1c9d-3` has names without a prefix, so it does not meet this | A file that the marked template numbers is no other numbering. A fixture with `**/{PREFIX}-{n}.md` and an empty Ledger |
| R8 | `AC-draft-7a1c9d-6`: "no tree that holds the draft makes `tessr sync --plan` print `nothing to sync`" | Not true of a draft moved out of the storage, to `docs/`. A draft moved where `exclude` applies is not decided: a mint refuses that folder, the sync says nothing | "below the storage path"; and the sync's refusal in an excluded folder, before any grant |
| R9 | `--in` is refused for "a folder of the tree" that differs by letter case | Not decided: a new folder below a parent that differs (`keps/SIG-A/new`); NFC, which every other comparison has (UGD-16.1.6); a file, a symbolic link; a name that is not portable (`keps/con`), today `E-MINT-TITLE`, which would blame the title; an Entry's own directory | One line each. Compare every component |
| R10 | `AC-draft-7a1c9d-4`: "no `next:` printed names `tessr relink`" | It cannot pass before defect 1 is repaired, and `designs/README.md` gives defect 1 to no piece | Name who repairs it, or split the bullet into a criterion that waits |
| R11 | `AC-draft-7a1c9d-11`, first paragraph | It passes on a build that does nothing: both fixtures are refused T5, with the same processes and the same finding | Require 200 bound entries and exit 0 on both |

## 3. Remarks

- **M1.** The design says that two `README.md` changed parent without an edit. `git log --no-merges -M100%
  --diff-filter=R -- keps/` in the clone shows four: `5963`, `4816`, `4330`, `1753`. The need is stronger.
- **M2.** "Keeps one file in one Registry by proof" (`ADR-draft-7a1c9d-1.3`) is not true of a Former prefix. The design's
  doubt 1 says so; the record should too.
- **M3.** ms-terminal: the mark also stands for `doc` itself, and there a Locator begins with `#`, which is defect 4.
  `--in doc` would mint one. `path = "doc"` avoids it only while no file lies there.
- **M4.** `AC-draft-7a1c9d-8`, the 500 pairs: a listing without a shared path proves nothing if the generator missed it.
  State how the listing always holds a witness when one exists.
- **M5.** `exclude` can name one number, so whether it "would leave out" a new file depends on the number won. Say which
  number is tested, and what a lost race does.
- **M6.** B2 is a defect of main without this piece: it belongs in `defects.md`.

## 4. The runs

Each has `schema = 15`, `remote = "origin"`, its files landed, then `tessr init`. In
`/tmp/claude-0/s/749649225957/scratchpad/trials/several-folders/review`, folders `t1` to `t10`.

1. `keps/b/2-two.md` committed, then deleted; Registry at `keps/a` adopts 1; path and template changed so that `keps/b`
   is read, landed, `tessr sync`. `tessr mint keps "Next" --plan`: `would mint KEP-2	keps/b/2-next.md`. (`t10`)
2. `1-one.md` adopted, `2-two.md` landed past the hook. `tessr mint adr "New"`: granted 2, `docs/adr/2-new.md`, beside
   `2-two.md`. (`t9`)
3. `aouter` at `docs`, `binner` at `docs/sub`, both `{n}-{title}.md`, `"named"`; then `docs/sub/2-s.md`. `tessr adopt
   docs/sub/2-s.md --plan`: `registry aouter holds only the files its template … names`, `next: to adopt it as AA-2 …`.
   Obeyed without `--plan`: `adopted AA-2	docs/2-s.md`. With the keys in the other order, it is adopted
   rightly. (`t3`, `t2`)
4. One Registry, `adr-{n}-{title}.md`, `"named"`; `docs/0002-two.md` staged; `tessr check --tree staged`. (`t7`)
5. `tessr registry move keps --path keps --plan` from `keps/sig-node`. (`t4`)
6. `tessr setup validate --worktree`: `valid (worktree)`; `tessr check`: `docs/sub/notes.md` once for `inner`, once for
   `outer`. (`t1`)
7. `path = "docs/adr"`, `"named"`, the default template; `tessr mint adr "New" --plan`. (`t5`)

## 5. Checked, and sound

- **The rulings.** `RUL-199` point 6 and its title are quoted exactly, and the new sentences say what the record decides.
  ADR-4.2 asks a design for the depth and the mint; both are answered. `RUL-182` point 1 is kept.
- **The schema.** No key is added, a build without the mark refuses it by T5, and schema 15 has no release (ADR-1.2).
- **One reading.** What follows the mark has a fixed number of `/`, and no field holds one, so the match is unique.
- **The history read** walks the storage path at any depth, by template and `exclude`, and is kept under both. At a first
  adoption, a number deleted in any folder stays taken.
- **The attributes** (`.gitattributes`) hold file registries alone, and `trees.by_prefix` admits two equal paths.
- **Figures, against the clones.** k8s-keps: 686 numbered `README.md`, three of them 0, so 683; `2133` twice; one `0752`;
  `sig-node` 139. mastg: 1,005 files, no number twice today; `MASTG-TEST-0381` added at 14:21 and 15:54 on 2026-06-16,
  deleted on 2026-06-23; the commit of `reused` deletes `MASTG-DEMO-0014.md`. stylecop: 211 pages in each of four
  folders, `SX1309S` among them. ms-terminal: 35 names under `doc`, less one excluded, 34. The dated folder of
  `KEP-20200310` is in the history.
- **Not checked:** the times, the 72 unknown ids, the eleven numbers of four series, the five configurations run whole.
- **Scope.** No key, no question at `init`. Two registries at one path serve stylecop alone of the thirty, and can leave
  this piece if B3 costs too much. B2 cannot leave: mastg nests `tools` in the root storage of `test`, and `tool` comes
  after `test` in key order, so `tessr adopt tools/…` would ask `test` (R).
