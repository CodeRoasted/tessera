# Where the knowledge of this repository contradicts itself

Audit of `main` at `a679143`, 2026-12-23. Nothing was corrected.

**Result.** 31 contradictions are proved, listed most harmful to a user first. Ten more need the owner, because a
ruling is on one side. Eight smaller ones and twelve wrong built marks follow. Four findings to correct first:

- Number 1: the guide tells a user who purged by mistake to run the command that frees the old numbers.
- Number 2: the guide says that restarting the agent revokes a key. It does not.
- Number 3: a branch can admit an agent host, which three texts say is impossible.
- Number 4: the guide's list of what leaves the machine omits the user's git name and email address.

How to read the tables:

- **Kind** is the number in your brief: 1, two entries that cannot both be true; 2, a guide or decision sentence that
  the code or a decision makes false; 3, a wrong built mark; 4, an entry that describes what a later one replaced.
- **Proof** names the trial in “Verified” below. I ran every trial of table 1 myself, except where it says otherwise.
- A script found each quoted sentence at the line given. “ … ” marks a cut. It also found each one unchanged on
  `contract/postponed` at `863c6d9`, so pull request #388 settles none of them as of that commit.
- “Code:” in a sentence's place means that the program, not an entry, contradicts the other sentence.

## 1. The contradictions

| # | Kind | One sentence | The other | Why both cannot hold | Which wins, and why | Smallest correction | Proof |
|---|---|---|---|---|---|---|---|
| 1 | 2 | “declare the Registry again, land it, and run the line the purge printed last.” (UG-18.3, `docs/user-guide/018-recovery-and-leaving.md:48-49`) | “its last line is `next: to number PLN from 1 again, move the horizon” (AC-130, `docs/acceptance-criteria.md:2151-2152`) | **A purge made by mistake is undone with the wrong command.** The last line frees the old numbers. The line that undoes the purge is the one before it, `if this purge was a mistake: …`. A user who follows the guide loses the protection of every old number. | AC-130 and the code: the output is right, the guide points at the wrong line. | UG-18.3: “run the command on the line that begins `if this purge was a mistake`”. The same words are in `src/tessr/manual/cases/UC-006-a-mistake-in-the-ledger.md:120` and `src/tessr/manual/examples/EX-027-tessr-ledger-purge.md:50`. | E1 |
| 2 | 2 | “Revoking a key therefore means redeploying: replace the trust file, then stop the engine or start the agent anew.” (KBG-3, `docs/kb-guide/003-serve-a-knowledge-folder.md:49`) | “With `lib-key` then removed from the trust file, every answer still serves `lib`'s part until the engine is stopped” (AC-581, `docs/acceptance-criteria.md:14555-14556`) | **Restarting the agent does not revoke a key.** A new agent joins the engine already running, which keeps serving the revoked part. The engine stops alone only after ten idle minutes. | AC-581, and KBG-3.1, which says to stop the engine. | Delete “or start the agent anew” here and at `docs/adr/ADR-030-*.md:1073-1074`. | E2 |
| 3 | 2 | “a branch cannot admit an agent host or turn on adoption for itself.” (UG-15, `docs/user-guide/015-configuration.md:99-100`) | “The MCP door's admission reads `[mcp]` from that configuration too” (ADR-1.2, `docs/adr/ADR-001-declared-desired-state-read-from-the-default-branch.md:196-197`) | **A branch can admit an agent host.** In a clone that holds no commit of the Default branch (`--single-branch`, as a hosted agent gets), the branch’s own `[mcp]` table admits the host. | ADR-1.2, the later entry (2026-12-17). As this is a security promise, the owner may prefer to change the code. | Add “except in a clone that holds no commit of the Default branch” in UG-15, in `docs/user-guide-depth/015-configuration-keys.md:240` and in ADR-12 (`docs/adr/ADR-012-*.md:215`). | E3 |
| 4 | 2 | “Only git traffic to your own remote: the Ledger refs, which carry the Registry key, each number and title, the clone id and a nonce.” (UG-17, `docs/user-guide/017-the-ledger.md:83-84`) | “A commit that binds, retires or releases a name of the Global registry (UG-12) is attributed to you: its author is git's author identity” (UGD-17, `docs/user-guide-depth/017-the-ledger.md:304-305`) | **What leaves the machine: the guide omits your git name and email.** The guide gives a closed list for a privacy question, and the list lacks a name and an email address that are pushed. | UGD-17 and the code. | Add to UG-17: “and, for a name of the Global registry, your git author name and email”. | E4 |
| 5 | 2 | “It does not adopt. A repository whose Desired state sets `policy.adopt_on_commit = true` uses `tessr setup hooks`, whose hook does.” (UGD-7, `docs/user-guide-depth/007-check-and-the-commit-hook.md:2582-2583`) | “A commit through the framework keeps the commit hook's adoption” (ADR-26, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:1288-1289`) | **The pre-commit framework’s hook does adopt.** The framework’s entry is `tessr system pre-commit`, which adopts and writes the remote Ledger at a commit the guide says writes nothing. | ADR-26. | Replace with “It adopts as the hook of `tessr setup hooks` does.” | E5 |
| 6 | 1 | “A number or a name once given is never given to another holder.” (UG-18, `docs/user-guide/018-recovery-and-leaving.md:112`) “no command closes a gap or numbers a Registry from 1 again.” (UG-17, `docs/user-guide/017-the-ledger.md:72-73`) | “Moving it forward is the one act that lets old numbers be given again” (UG-18.5, `docs/user-guide/018-recovery-and-leaving.md:59`) | **“Never given again” has an exception.** Both are stated without reserve, and moving the Horizon does what the first two exclude. | UG-18.5, with RUL-158 and ADR-13. | Add “unless you move the Horizon past it (UG-18.5)” to both sentences. | E1 |
| 7 | 2 | “opened to the command line and to the MCP door, over a clone and over an imported Knowledge base alike” (ADR-36, `docs/adr/ADR-036-tessr-find-one-registry-a-query-narrowed-in-four-stages-by-what-its-configuration-declares-in-a-repository-or-over-a-knowledge-base-file.md:100-101`) | Code: `src/tessr/doors/cli.py:2535` reads `ledger_digest`, which the stamp of a folder of two files does not hold. | **`tessr find` crashes with `--every-registry` over a merged folder.** The command ends in a Python traceback. | ADR-36: a defect of the code. | Print the stamp of a merged folder as `brief` does. | E6 |
| 8 | 2 | “The words keep the passages that hold all of them, whatever their case” (UG-4, `docs/user-guide/004-brief.md:215`) “A word is compared whatever its case” (UGD-4, `docs/user-guide-depth/004-brief.md:505-506`) | “One that holds an upper-case letter is exact.” (ADR-36, `docs/adr/ADR-036-tessr-find-one-registry-a-query-narrowed-in-four-stages-by-what-its-configuration-declares-in-a-repository-or-over-a-knowledge-base-file.md:229`) | **In `find`, a word with an upper-case letter is exact.** A search for `CACHE` or `Cache` misses text the guide says it finds, and says nothing. | ADR-36 (and AC-503). | Both guides: “a word in lower case matches any case; a word with an upper-case letter is exact”. | E7 |
| 9 | 2 | “A field an Entry does not write fails every comparison, and the row counts those Entries as `not written`.” (UGD-4, `docs/user-guide-depth/004-brief.md:528`) | “**A field not written satisfies `!=`, `!~` and the not-written form, and nothing else.**” (ADR-36, `docs/adr/ADR-036-tessr-find-one-registry-a-query-narrowed-in-four-stages-by-what-its-configuration-declares-in-a-repository-or-over-a-knowledge-base-file.md:197`) | **In `find --where`, an unwritten field can match.** `!=` is a comparison: it fails for one sentence and holds for the other. | ADR-36 (RUL-198.4, AC-500). | UGD-4: “fails every comparison except `!=` and `!~`”. | E7 |
| 10 | 2 | “With two files or more admitted, the engine serves none of them and names each `E-KB-MERGE`.” (UGD-6, `docs/user-guide-depth/006-mcp-door-and-prompt-hint.md:794`) | “The engine of a knowledge folder merges its files when it starts” (ADR-38, `docs/adr/ADR-038-a-merged-knowledge-base-keeps-each-part-whole-tells-parts.md:46`) | **Two Knowledge base files are merged, not refused.** One serves nothing, the other serves all. | ADR-38 (KBG-3 agrees). | Replace the sentence with “Two files or more are merged when the engine starts (KBG-3)”. | E6 |
| 11 | 2 | “Every command takes `--json`, which prints one object. The `exit` field holds the exit code.” (UG-19, `docs/user-guide/019-engine-and-command-line.md:85`) | Code: `status`, `brief`, `resolve`, `find` and `mint --plan` print no `exit` on success; `tessr explain stamp --json` is refused `E-CLI-USAGE`. | **Most `--json` answers have no `exit` field.** A script that reads `exit` gets nothing on success, and one command takes no `--json`. | The code, unless the owner wants the promise kept. | “Every command but `explain` takes `--json`. A refusal and `check` hold the exit code in `exit`.” | E8 |
| 12 | 4 | “git add .tessera/moves && git commit -m "Restore ADR-3", then land that commit on main (merge or pull request)” (AC-445, `docs/acceptance-criteria.md:10550`) | “`git add .tessera/moves && git commit -m "Record what tessr sync wrote"; land that commit on main (merge or pull request)` (amended on 2026-11-30)” (ADR-26, row 20 of its table, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:3137`) | **The `next:` of a restore on a branch cannot be pasted.** The decision’s row covers every landing of the Moves file on another branch, though its example is the line of `sync`. The criterion and the code keep the replaced form for a restore. Pasted, bash refuses it: `syntax error near unexpected token`. | ADR-26 (amended on 2026-11-30). | Use `; land that commit on main (merge or pull request)` in AC-445 and `src/tessr/engine/service.py:10302`. | E9 |
| 13 | 2 | “A draft needs no right to push and no access to the remote, so it works offline too.” (UGD-17.6.1, `docs/user-guide-depth/017-the-ledger.md:214-215`) | Code: in a drafting tree, `tessr retire ADR-1 --force` with the remote out of reach is refused `E-ALLOC-REMOTE`, exit 2. “A drafted act reads the view `tessr system fetch` keeps, and writes its line or its draft.” (ADR-34, `docs/adr/ADR-034-recovery-every-way-a-ledger-goes-wrong-has-one-previewed-command-back.md:557`) | **Drafting does not work offline for every act.** The sentence before the first quote says that `tessr draft start` drafts every act. `mint` works offline; `retire` does not. | ADR-34’s sentence, so the code should change. An earlier line of ADR-34 (:155, “just fetched, as every act does”) explains the code, and is the one to amend. | Until the code changes, UGD-17: “`tessr mint` works offline; `tessr retire` reads the remote”. | E10 |
| 14 | 2 | “until someone who may push checks the branch out and runs `tessr sync`. The sync grants each number and rewrites each Provisional id.” (UGD-17.6.1, `docs/user-guide-depth/017-the-ledger.md:218-219`) | “\| `tessr sync`, `tessr sync --plan` \| prints the validation's plan, `tessr draft stop --plan`'s lines, writes nothing, exit 0 \|” (ADR-34, `docs/adr/ADR-034-recovery-every-way-a-ledger-goes-wrong-has-one-previewed-command-back.md:546`) | **A maintainer’s `tessr sync` grants nothing on a drafting branch.** The same section recommends `tessr draft start`; on such a branch `sync` only prints a plan and exits 0, so the maintainer thinks the numbers are granted. | ADR-34. | Add “or `tessr draft stop`, when the branch was drafted with `tessr draft start`”. | E10 |
| 15 | 1 | “A bound, retired or unbound Entry's Citation resolves, as a Registry's does.” (UGD-12.9, `docs/user-guide-depth/012-file-registries-and-names.md:453`) | “`check` refuses each `<PREFIX>-<n>` of the Global registry outside markdown code, `E-CITE-NAME-NUMBER`, in every tree” (UGD-12.8.1, `docs/user-guide-depth/012-file-registries-and-names.md:374-375`) | **A Global registry number is refused, not resolved.** Two sections of one file give opposite verdicts for the same token. | UGD-12.8.1 (RUL-172.2; ADR-23, `docs/adr/ADR-023-*.md:1260`). | UGD-12.9: replace the first sentence and its four bullets with a reference to UGD-12.8.1; amend ADR-23 `:54` and `:141` likewise. | E11 |
| 16 | 2 | “`E-CITE-PROVISIONAL` aside, is a debt finding … it never blocks a commit.” (UGD-8, `docs/user-guide-depth/008-citing-in-depth.md:1004-1005`) | “`E-CITE-PROVISIONAL` and `E-CHECK-CONFLICT` aside, is a debt finding” (ADR-7, `docs/adr/ADR-007-one-citation-definition.md:449-450`) | **A conflict marker blocks in a debt file too.** The guide names one exception, the decision two. | ADR-7. | UGD-8: add `E-CHECK-CONFLICT` to the exception. | E12 |
| 17 | 2 | “A file name may pad the number (`DEC-012-cache.md`); an id never does.” (UG-8, `docs/user-guide/008-citing.md:10-11`) | “is read as the number: `DEC-5`, `DEC-05` and `DEC-005` all cite `DEC-5`” (UGD-8, `docs/user-guide-depth/008-citing-in-depth.md:589`) | **Leading zeros are accepted by default.** A reader who writes `DEC-005` to mention a file, trusting UG-8, writes a Citation that `check` judges. | UGD-8 (RUL-182.2, ADR-7). | UG-8: “Write it without leading zeros; by default `DEC-012` is read as `DEC-12`.” | E12 |
| 18 | 2 | “what happens to a Citation in shown text whose target the view withholds (section 4): `block`, the default, or `remove`.” (KBG-1, `docs/kb-guide/001-export-a-view.md:57-58`) | Code: `src/tessr/kb/policy.py:25` accepts `block`, `remove`, `allow` and `redact`. “Built on 2026-12-14: `tessr kb export` under `dangling = "redact"`.” (AC-330, `docs/acceptance-criteria.md:7666`) | **The export guide hides two policies and one option.** A publisher who needs `redact`, the one policy that hides that a target exists, reads that it does not exist. AC-332 (`docs/acceptance-criteria.md:7714`) also still says that the exporter refuses `redact`. | AC-330 and ADR-30. | KBG-1: list the four values, and `foreign = "mark"` at `:111`; strike the clause in AC-332. | E13 |
| 19 | 1 | “a commit that declares or tightens a shape is judged by the one it replaces, and the shape lands in its own commit before the entries it governs” (ADR-21, `docs/adr/ADR-021-the-entry-shape.md:111-112`) | “**A tightening is read from the tree**” (ADR-8, `docs/adr/ADR-008-check-is-the-only-tree-gate.md:102`) | **A tightened shape is judged by itself, not by the one it replaces.** Under ADR-21 the tightening commit passes; under ADR-8 it is refused when an old entry lacks the new field. | ADR-8 (UGD-14.3.1 agrees). | ADR-21 `:111-112` and `:269-271`: mark as replaced by ADR-8.2. Check UGD-14 `:230` and `:248-249`. | E14 |
| 20 | 4 | “its verdict ends with ` (<d> drafting findings a commit refuses)`, so `✓ 0 findings` alone means a commit of those bytes passes” (ADR-8, `docs/adr/ADR-008-check-is-the-only-tree-gate.md:31-32`) | “**no tick, and exit 1, while the working tree holds a finding a commit refuses.**” (ADR-26, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:830-831`) | **`check` on an unfinished tree: tick and exit code.** The first describes the output the second withdrew. | ADR-26 (built 2026-12-02, AC-298). | ADR-8 `:30-32` and the row at `:1024`: replace with the new verdict line and exit 1. | E14 |
| 21 | 3 | “`tessr sync` granting the draft `ADR-8` rewrites that heading to `## ADR-008.D1 — `” (AC-339, `docs/acceptance-criteria.md:7982`) | “**A draft's label holds its Provisional id, and `sync` renders it** (decided, not built” (ADR-4, `docs/adr/ADR-004-two-forms-the-registry-form-and-the-document-form.md:331`) | **A label rendered by `sync`, stated built, is not.** The clause carries no mark in a criterion otherwise built; the decision says it is not built. Run, the heading keeps the draft id after `sync`. | ADR-4. | Mark that clause of AC-339 as decided and not built. | E12 |
| 22 | 1 | “`tessr status` never fetches” (UGD-9, `docs/user-guide-depth/009-entry-states-and-moves.md:121`) “`tessr status` uses the view as last fetched and never touches the network.” (UGD-17, `docs/user-guide-depth/017-the-ledger.md:15-16`) “`check --tree default` exits 2 with `E-CHECK-LEDGER`, never 0 or 1.” (AC-76, `docs/acceptance-criteria.md:1158`) | “From the command line, `status` and `status <registry>` fetch the ledgers once when nothing shows they were fetched” (UGD-17, `docs/user-guide-depth/017-the-ledger.md:34-35`) “**the commit hook fetches as the command line does, only before it refuses a commit for numbers above the view.**” (ADR-26, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:517-518`) | **“Never fetches”, in reads that fetch.** In a fresh clone, `status` and `check` do fetch, and `check --tree default` exits 0. | The later ADR-26.2.8 and RUL-187. | Say “fetches only when …” in UGD-9 `:121`, UGD-17 `:15-16` and AC-76; mark as replaced ADR-26 `:483` and `:4171`, ADR-8 `:84`, ADR-2 `:483`. | E15 |
| 23 | 2 | “the Global registry's key given to `ledger reset`, which does not reach it (UGD-18)” (UGD-20, `docs/user-guide-depth/020-errors-by-code.md:83`) | “**`tessr ledger reset <the Global registry's key>` is accepted**” (ADR-34, `docs/adr/ADR-034-recovery-every-way-a-ledger-goes-wrong-has-one-previewed-command-back.md:200`) | **`ledger reset` does reach the Global registry.** A red button is documented as unable to touch names, and it can. | ADR-34 (ADR-13.2 agrees). | Strike the clause in UGD-20; amend ADR-23 `:701`. | E11 |
| 24 | 4 | “names a path that is no folder, the root of the working tree, a path under `.git`” (UGD-20, `docs/user-guide-depth/020-errors-by-code.md:62`) | “`E-DECLARE-PATH` is no longer raised for the root” (ADR-26, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:1421`) | **The repository root can be declared.** The error’s description, `tessr explain E-DECLARE-PATH` included, names a case the command accepts. | ADR-26 (AC-541). | Strike “the root of the working tree” in UGD-20 and `src/tessr/foundation/errors.py:103-108`; review AC-318 `:7276`. | E16 |
| 25 | 3 | “and `find` once it is built (ADR-36)” (ADR-37, `docs/adr/ADR-037-a-session-above-its-clone-the-doors-read-the-one-tessera.md:96`) | “From there `tessr` only reads: `brief`, `resolve`, `status`, `check` and `system hint`, and the MCP door.” (UG-19, `docs/user-guide/019-engine-and-command-line.md:106-107`) | **`find` is refused in a folder above a clone.** `find` is built, so the decision’s condition is met; the code and the guide still leave it out. | ADR-37. | Add `find` to `FOLDER_READS` (`src/tessr/doors/cli.py:1295`), then to UG-19. | E16 |
| 26 | 2 | “`tessr init` installs two hooks” (UG-7, `docs/user-guide/007-a-commit-refused.md:155`) “printed by the hook itself, the commit or the merge refused” (UGD-20, `docs/user-guide-depth/020-errors-by-code.md:250`) | “The command writes three hooks” (UGD-7, `docs/user-guide-depth/007-check-and-the-commit-hook.md:1971`) “makes its merge commit, exits 0” (AC-463, `docs/acceptance-criteria.md:10996`) | **Two hooks or three, and a merge that is not refused.** Three files are written. The third, `post-merge`, runs once the merge is made: `E-HOOK-TESSR` then reports a merge that stands unchecked. | UGD-7 and AC-463. | UG-7: “three hooks”. UGD-20: “the commit or the merge refused, or, from `post-merge`, the merge made and not checked”. | E17 |
| 27 | 2 | “Without it, a commit is refused `E-CHECK-LEDGER`.” (UGD-3.1.1, `docs/user-guide-depth/003-drafting.md:46-47`) | Code: with no Ledger on the remote, `tessr mint --provisional` then `git commit` both exit 0. ADR-8.2 judges an absent Ledger as its initialisation. | **A draft needs no Ledger first.** The guide imposes a landing and a convergence that are not needed. | ADR-8.2 and the code. | Say that the absent Ledger is judged as its projection (UGD-7.1.19), and refused only when that projection fails. | E17 |
| 28 | 1 | “every command asks `origin` again after each fetch, and refuses with `E-CONFIG-SOURCE` while `origin` does not answer” (UG-1.2, `docs/user-guide/001-start-here.md:41-42`) | “answer from your checked-out tree, judged by its own configuration.” (UG-10, `docs/user-guide/010-working-in-a-team.md:54`) | **A clone with no Default branch still reads.** Not every command refuses: `brief` and `resolve` answer. | UG-10 (ADR-1.2). | UG-1.2: “`tessr check` and every command that writes”. | E15 |
| 29 | 2 | “The run exits 2 with one `E-CHECK-LEDGER` per such Ledger.” (UGD-7.1.19.4, `docs/user-guide-depth/007-check-and-the-commit-hook.md:1238-1239`) “land the declaration without the citation of <id>” (UGD-7.1.19.4, `docs/user-guide-depth/007-check-and-the-commit-hook.md:1253`) | “it exit 1 with `E-CITE-UNKNOWN` at that Citation, never `E-CHECK-LEDGER`” (AC-135, `docs/acceptance-criteria.md:2360`) | **An unknown Citation in a declaring commit: exit 1, not 2.** The guide lists the Citation among the causes of exit 2. | AC-135 (RUL-175). | Remove the Citation from the list in UGD-7.1.19.4; ADR-5 `:434` gives the same old answer. | E15 |
| 30 | 4 | “**`sync --digest` leaves.**” (ADR-26, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:474`) | “`tessr sync --digest <the plan's digest>` applies that plan” (AC-454, `docs/acceptance-criteria.md:10776`) | **`sync --digest` is still there.** The option was removed by one entry and is specified by a later one. | AC-454 with ADR-34, later. | ADR-26 `:474`: mark as replaced by ADR-34. | E16 |
| 31 | 1 | “in Local mode it writes `default_branch` as the branch checked out” (AC-304, `docs/acceptance-criteria.md:6979`) | “With `main` held, the same run on `feature` writes `default_branch = "main"`” (AC-272, `docs/acceptance-criteria.md:5594-5595`) | **Local mode: which branch `init` writes.** On `feature` with `main` held, they give two values. | AC-272: the code does it. The preceding clause of AC-304 (every command refuses with no remote HEAD) also contradicts AC-272 `:5606`. | AC-304: refer to AC-272 for both clauses. | E17 |

## 2. A ruling is on one side: the owner decides

By your rule the ruling wins. In most of these rows the build, or a later ruling, has moved on, so the smallest
correction is to amend the ruling, which only you can do.

| Subject | The ruling, or the text that carries it | What differs | State, and the choice |
|---|---|---|---|
| RUL-197.3: a merge must fail when a cited Entry is missing | “A source that is present and lacks a cited Entry is refused: the merge fails by default.” (RUL-197.3, `docs/rulings.md:1948-1949`) | “the part's view does not show the cited node, or its repository does not hold it at that commit” (KBG-2, `docs/kb-guide/002-merge-files.md:77`) | The merge prints `bindings 1 verified, 1 absent` and exits 0; `tessr kb merge -h` has no strict option (E13). ADR-38 made `absent` a verdict. By your rule the ruling wins: either the code fails by default, or the ruling is amended. |
| RUL-59: size of an MCP answer | “65 536 bytes per response” (RUL-59, `docs/rulings.md:422`) | “`mcp.max_bytes` (default 48 000)” (ADR-12, `docs/adr/ADR-012-the-mcp-door.md:140`) | The code has 48 000 (`src/tessr/config/config.py:1422`). ADR-12 cites the ruling and gives a sound reason (Claude Code shows a result inline up to 50 000). Amend the ruling. |
| RUL-174.2: no text shows the number of a name | “No text a person reads shows it” (ADR-23, `docs/adr/ADR-023-names-the-global-registry-where-writing-a-declared-name-cites-it.md:1282`) | “LEX-2 · Gadget · lexicon ·” (AC-547, `docs/acceptance-criteria.md:13368`) | `tessr brief Gate --short` prints the number (E11). The ruling wins, so AC-547 and the code should drop it. |
| RUL-111, RUL-2, RUL-11, RUL-17: two configuration files | “`tessr init` writes `.tessera/registries.toml` and `.tessera/storage.toml` and nothing else” (RUL-111, `docs/rulings.md:782`) | “`.tessera/storage.toml` is removed.” (RUL-148, `docs/rulings.md:1140`) | The later ruling wins and the code follows it. Rewrite the four earlier ones. |
| RUL-153.11: `--provisional` becomes `--draft` | “**`--provisional` becomes `--draft`, and Provisional id becomes Draft id**” (RUL-153.11, `docs/rulings.md:1314`) | RUL-174.4 and RUL-180.4 use `--provisional`; `tessr mint adr X --draft` is refused. | Never done and never withdrawn. Withdraw it or plan it. |
| RUL-26: where a confirmation is recorded | “whose record lives in the Registry's Ledger” (RUL-26, `docs/rulings.md:190`) | “**A confirmation is recorded in the tree, in its moves file**” (ADR-6, `docs/adr/ADR-006-the-identity-of-a-cited-section-never-guessed.md:158`) | The code follows ADR-6. Amend the ruling; ADR-6 `:827` and AC-58 `:956` also keep the old place. |
| RUL-150.6: notices on standard output | “every other line, each notice included, to standard output” (RUL-150.6, `docs/rulings.md:1178-1179`) | “the unfinished notices, when the working tree holds unfinished findings, on standard error” (UGD-7, `docs/user-guide-depth/007-check-and-the-commit-hook.md:1296`) | The code uses standard error (E14). Amend the ruling. |
| RUL-125: the links of a file that moves | “so is the file of an Entry that moves, whose move stays exact so that it keeps its id” (RUL-125, `docs/rulings.md:911`) | “a moving Entry's own links are rewritten too, its move still proven, ADR-5.2” (ADR-8, `docs/adr/ADR-008-check-is-the-only-tree-gate.md:220`) | ADR-8 cites the ruling for the opposite of what it says. A reader ran it: the links are rewritten. Amend the ruling. |
| RUL-151.1: a skill for writing agents | “a skill points every writing agent to it” (RUL-151.1, `docs/rulings.md:1194`) | Commit `f4744ae` (2026-12-22) removed `.claude/skills/writing-rules`. | Your own brief told me to read that skill. Amend the ruling or restore the skill. |
| RUL-177.1: which half this repository is | “**This repository is the private half** (RUL-177, RUL-190): it keeps the Measurements, Audits, Baselines and Tasks registries” (ADR-33, `docs/adr/ADR-033-scopes-one-knowledge-base-across-repositories-each-repository-judging-its-own-citations.md:392-393`) | `.tessera/registries.toml` on `main` declares none of these four registries, and `scope = "tessera"`. | On this public repository the sentence is false. State which repository it speaks of. |

## 3. Wrong built marks

The first ten rows say “not built” of something that works. The last two are the reverse.

| Mark | How it was checked |
|---|---|
| “Not built: `find` over an imported Knowledge base (section 2.10)” (ADR-36, `docs/adr/ADR-036-tessr-find-one-registry-a-query-narrowed-in-four-stages-by-what-its-configuration-declares-in-a-repository-or-over-a-knowledge-base-file.md:35`) | ran: `tessr find lib::decisions git` in a folder of two files answers |
| “*Amended* on 2026-12-06 (RUL-198; decided, not built): a top-level word, `tessr find [<registry>] …`” (ADR-26, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:52`) | ran: `tessr find` answers |
| “(to sign; not built): **before the first convergence, `status` reads the projection.**” (ADR-26, `docs/adr/ADR-026-the-command-line-a-short-daily-vocabulary-the-plumbing-under-groups.md:352-353`) | a reader ran it |
| “the release workflow that publishes is not.” (ADR-32, `docs/adr/ADR-032-the-command-line-explains-itself-help-with-examples-the-words-it-prints-and-pages-pinned-to-the-build.md:15`) | `.github/workflows/release.yml` exists |
| “*Amended* on 2026-12-16 (decided, not built): `identity` there is the file's content identity” (ADR-30, `docs/adr/ADR-030-the-second-floor-a-sidecar-exports-one-view-of-the-knowledge-base-at-a-commit-read-without-git-or-an-engine.md:1158`) | a reader ran it; same mark at `docs/acceptance-criteria.md:7707` and `:13889` |
| “Once built, `tessr ledger restore` returns such a name to its own Entry” (ADR-23, `docs/adr/ADR-023-names-the-global-registry-where-writing-a-declared-name-cites-it.md:1384-1385`) | ran: the command exists |
| “(to sign; not built): **a name that states an id of another numbering is adopted only by its own path.**” (ADR-5, `docs/adr/ADR-005-adoption-in-place-derived-states-human-ids-only.md:222-223`) | a reader ran it |
| “(to sign; not built): **`resolve` and `brief` judge an absent Ledger as `check` does.**” (ADR-8, `docs/adr/ADR-008-check-is-the-only-tree-gate.md:807`) | a reader’s trials and tests; same for the marks at `:61`, `:235`, `:309`, `:791` and `:828` |
| “Decided, not built: the graph answer and the Knowledge base file carry what `find` reads” (AC-505, `docs/acceptance-criteria.md:12213`) | a reader ran its main clauses |
| “is a finding that names the Entry and the line, so an ending lands in the pull request that removes its row or file (decided, not built).” (AC-17, `docs/acceptance-criteria.md:216-218`) | has a test: `tests/system/test_dogfood.py:253`, `:270`, `:647` |
| “`tessr resolve NOTE-1` exits 1, its message holding `NOTE is declared in your working tree and not yet on origin/main`” (AC-414, `docs/acceptance-criteria.md:9791-9792`) | the reverse: stated built, while ADR-32 `:516` says “not for a prefix or a name” |
| “in a markdown file's body they also offer the code span only when git tracks a file named” (AC-235, `docs/acceptance-criteria.md:4420`) | the reverse: ADR-7 `:475` says “decided, not built; RUL-167.2” |

## 4. Smaller contradictions

| One sentence | The other | Wins |
|---|---|---|
| “**`--provisional` is refused** on the Global registry (`E-CLI-USAGE`).” (ADR-23, `docs/adr/ADR-023-names-the-global-registry-where-writing-a-declared-name-cites-it.md:211`) | “`tessr mint lexicon "<name>" --provisional` writes the declaring row and no Ledger.” (AC-453, `docs/acceptance-criteria.md:10751`) | AC-453; ran it, it writes the row |
| “`--heading` keeps the parts whose own title matches” (UGD-4.8.2, `docs/user-guide-depth/004-brief.md:502`) | “keeps each heading whose title matches, and everything under it.” (ADR-36, `docs/adr/ADR-036-tessr-find-one-registry-a-query-narrowed-in-four-stages-by-what-its-configuration-declares-in-a-repository-or-over-a-knowledge-base-file.md:164`) | ADR-36; ran it |
| “are served by one background process per clone” (UG-19, `docs/user-guide/019-engine-and-command-line.md:3`) | “Each working tree has its own engine, lock and log.” (UG-19, `docs/user-guide/019-engine-and-command-line.md:41`) | the second; texts read |
| “`tools/list` returns exactly the five tools in that order” (AC-93, `docs/acceptance-criteria.md:1402`) | “Each source lists the nine tools it serves” (ADR-12, `docs/adr/ADR-012-the-mcp-door.md:36-37`) | ADR-12; texts read |
| “needs `git remote set-head <remote> --auto` once per clone** before any verb runs” (ADR-1, `docs/adr/ADR-001-declared-desired-state-read-from-the-default-branch.md:549-550`) | “A clone that holds no commit of the Default branch still reads” (UG-10, `docs/user-guide/010-working-in-a-team.md:51`) | UG-10; ran it |
| “`ADR-3`, retired and removed: with `history` unset, its line holds its title, `state`, `reason` and `superseded_by`” (AC-328, `docs/acceptance-criteria.md:7601`) | “under `public.toml`, `ADR-3`'s card holds no `reason`” (AC-569, `docs/acceptance-criteria.md:13955`) | AC-569; texts read |
| “declaring nine registries, with the prefixes `AC`, `ADR`, `AUD`, `BASE`” (AC-17, `docs/acceptance-criteria.md:201-202`) | `.tessera/registries.toml` declares neither Audits nor Baselines | the configuration; texts read |
| “`--changed` judges an Entry whose bytes changed” (UGD-14, `docs/user-guide-depth/014-entry-shapes.md:167`) | “for a File registry, whose rows share its one file, all its rows or none.” (ADR-8, `docs/adr/ADR-008-check-is-the-only-tree-gate.md:558-559`) | ADR-8; found by a reader |

## 5. Verified

All trials ran in throwaway repositories with a local bare remote, with the program of this commit (`tessr
0.1.0.dev6+unreleased`). Long output is cut with `…`.

**E1. Purge.** A Registry `plan` with `PLN-1` retired, then its tables removed and landed.

```
$ tessr ledger purge plan          (confirmed; its last two lines)
if this purge was a mistake: declare plan again, then tessr ledger reset plan --plan --include aa71ee2c…
next: to number PLN from 1 again, move the horizon …: tessr setup horizon e93890fd…; to keep its numbers taken…
```

After declaring `plan` again and landing it, I followed the last line, as the guide says. `tessr setup horizon` gave
the notice `frees PLN-1 to PLN-1`, and `tessr mint plan "Another"` then granted `PLN-1` a second time. The line above
it gives the right plan: `retired 1: PLN-1`, `next: restore it with: git push origin aa71ee2c…:refs/tessera/alloc/plan`.

**E2. Key.** A folder serving `app` and `lib`; I removed `lib`'s key from `trust.toml`, then started a new
`tessr system mcp --kb kb`. It still answered `lib::ADR-1`. After `tessr system engine stop --kb kb`, the same call was
refused `E-KB-NO-PART`.

**E3. Admission.** `[mcp]` admits the client `sneaky` on branch `feat` alone. In a full clone on `feat`,
`tessr system mcp --client sneaky` is refused `E-MCP-CLIENT`. In `git clone --single-branch -b feat`, it is admitted.

**E4. Identity.** After `tessr mint lexicon Door`, the log of the Global registry's ref on the remote:
`Jane Private <jane@private.example> | Mint TERM-2`.

**E5. Framework hook.** I ran its entry, `tessr system pre-commit`, with `policy.adopt_on_commit = true`: `adopted ADR-2
docs/adr/new.md`, exit 0, and the remote's `alloc/adr` moved from `178aa6c5` to `4e975577`. I did not run the pre-commit
framework itself.

**E6. Folder of two files.** `tessr status` lists both parts and `tessr find lib::decisions git` answers.
`tessr find --every-registry git` ends in `KeyError: 'ledger_digest'` at `src/tessr/doors/cli.py:2535`, exit 1. With one
file it works.

**E7. Find.**

```
$ tessr find adr cache       4     cache    1  1  1      exit 0
$ tessr find adr CACHE       4     CACHE    0  0  0      exit 0
$ tessr find adr --where 'Status != superseded' --list
3     --where Status != superseded        2        5        9  not written 2, off shape 0
```

The last list includes `ADR-2`, shown `Status: not written`. `--heading` on a parent title also lists `ADR-1.decision.detail`.

**E8. JSON.** Reading `exit` from the answer: absent for `status`, `brief ADR-1`, `resolve ADR-1`, `find adr cache` and
`mint --plan`; `0` for `check`; `1` for the refusal of `brief ADR-99`. `tessr explain stamp --json` prints
`"message":"--json is no option of tessr explain"`, exit 1.

**E9. Restore.** On a branch, I gave the printed `next:` line to bash: `syntax error near unexpected token '('`, exit 2.

**E10. Drafting.** After `tessr draft start` on `feat`, with the remote set to `/nowhere`: `tessr mint adr Off` exits 0;
`tessr retire ADR-1 --force` exits 2, `E-ALLOC-REMOTE`. A second clone that may push ran `tessr sync` on the pushed
branch: `would grant ADR-draft-b03050-1 -> ADR-3`, `nothing above is written until the draft is validated`, exit 0, and a
clean tree.

**E11. Global registry.** `TERM-1 and TERM-99 and TERM-1.x and TERM-001` in a staged file gives four
`E-CITE-NAME-NUMBER`. `tessr ledger reset lexicon --floor 10 --plan` prints `reset lexicon (remote origin): epoch 1` and
exits 0. I ran only the plan; a reader applied it. `tessr brief Gate --short` prints `TERM-2 · Door · lexicon · …` when
the row of Gate cites Door. `tessr mint lexicon Flange --provisional` writes `TERM-draft-5c898d-1`.

**E12. Citations and labels.** In a file of `citations.debt`: `error[E-CHECK-CONFLICT]: old.md:2:1`, exit 1. “See
ADR-001.” in a README is no finding, and `brief ADR-1` lists `README.md:1` as its Citer. For the label, the skeleton's
heading is `## ADR-draft-246c74-001.D1 — Keep`, and it is the same after `tessr sync` granted the number.

**E13. Knowledge base.** `tessr kb export` succeeds with `dangling = "allow"` and with `"redact"`. A merge whose cited
Entry is missing prints `bindings   1 verified, 1 absent`, exit 0. I did not run `foreign = "mark"`; a reader did.

**E14. Check.** A required field added to a shape, staged alone: `E-SHAPE-FIELD … ADR-1 lacks the required field Status`.
On an unfinished tree: `1 unfinished finding in 1 file, which a commit refuses`, exit 1, with `notice[unfinished]` on
standard error.

**E15. Fetching, and clones with no Default branch.**

```
$ git clone remote.git fresh && cd fresh && tessr check --tree default
✓ 0 findings
stamp: commit c34a75d4cfab · default branch c34a75d4cfab · ledgers f3e0effaa16e (fetched by this run)     exit 0
```

`tessr status lexicon` in a fresh clone took the Ledger refs from 0 to 2. With no remote HEAD and `origin` set to
`/nowhere`, `tessr brief ADR-1` and `tessr resolve ADR-1` exit 0; `tessr status` and `tessr check` are refused
`E-CONFIG-SOURCE`. For the declaring commit, `tessr check --tree HEAD` prints `error[E-CITE-UNKNOWN]:
docs/note/NT-1.md:3:5: NT-9 was never allocated in registry note`, exit 1. The fetch by the commit hook in a stale clone
was run by a reader.

**E16. Root, folder, digest.** `tessr setup declare . --key root --prefix RT --plan` prints `would declare root at .`,
exit 0, while `tessr explain E-DECLARE-PATH` still names “the root of the working tree”. In a folder above a clone,
`tessr find adr x` is refused `E-ROOT-WRITE`, `expected a read: tessr brief, resolve, status, check, system hint or
system mcp, found tessr find`. `tessr sync --digest 1234` is known and refused `E-SYNC-MOVED`.

**E17. Hooks, first draft, Local mode.** `tessr setup hooks` writes three files. A merge with no `tessr` on the PATH is
made, exit 0, with `error[E-HOOK-TESSR]: post-merge: … so the merge it made is not checked`. With no Ledger on the
remote, a provisional `mint` and its commit exit 0. With no remote, on `feature` with `main` held, `tessr init
--defaults` prints `default branch: main`.

**Read, not run.** The rows marked “texts read” compare two texts only. “A reader” is one of nine subagents that read the
registries whole and made trials in the same kind of throwaway repository. I did not run those trials again.

## 6. Inferred

- **The upgrade recipe may have no URL to change.** “with `@<commit>` added to the URL”
  (UG-1, `docs/user-guide/001-start-here.md:253-254`) follows an install, `uv tool install tessr` (`:25`), that has no
  URL. I did not try an upgrade. Smallest correction: give the full command.
- **More old text probably remains in ADR-2, ADR-23, ADR-26 and AC.** The readers noted about sixty further mismatches of
  criteria's literal output, amended decisions and in-depth guides. I did not check them again, so they are not listed.

## 7. Candidates dropped, with the sentence that explains them

- RUL-67 and RUL-19: RUL-193 and RUL-201 amend them by name. RUL-155.2: RUL-212.2 replaces it by name.
- Old command names in the rulings: RUL-191.2 says that they are the names of their day.
- ADR-12's “eight tools” and `--kb` inside a clone: each carries a dated amendment.
- AC-77, AC-89, AC-205, AC-262 and AC-508, with the rulings' lines “Every point is decided and not built”: branch
  `contract/postponed` settles them or plans to.

## 8. Coverage

**Read whole:** `AGENTS.md`; `docs/rulings.md`; the 34 files of `docs/adr`; the 573 criteria of
`docs/acceptance-criteria.md`; the 21 files of `docs/user-guide`; the 19 of `docs/user-guide-depth`; `docs/kb-guide`.
I read the rulings, ADR-17 and ADR-24 myself; subagent readers read the rest.

**Not read:**

- `.claude/skills/writing-rules` is not on `main`: commit `f4744ae` removed it on 2026-12-22. I read its last version
  from git, and ADR-24, where the rules are.
- The user cases and command examples in `src/tessr/manual`, except UC-6, EX-27, EX-32, EX-43 and EX-48.
- Most of `src/tests`. The search for criteria without a test, or marked wrongly, is therefore not complete.

**Not run:**

- The test suite. One reader ran two tests of `tests/system/test_install.py`, which passed.
- Windows and macOS, the timing criteria, several clones racing for a number, and Temporary registries.
- The GitHub Action, the pre-commit framework and real agent hosts.
- `tessr kb import`, `tessr kb text` and the signing of files.
