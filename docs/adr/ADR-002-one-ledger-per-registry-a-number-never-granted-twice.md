# ADR-2 — One Ledger per Registry, a number never granted twice

## 1. Context

A number is an Address that must never rot: once `ADR-12` names a document, no other document may
ever receive it, whatever branch, clone or agent minted it, and with no server beyond the team's
own git remote. Branches cannot hold counters: two branches would mint the same number and
discover it at merge.

## 2. Decision

- **One Ledger per Registry, on a git ref outside every branch** (RUL-3):
  `refs/tessera/alloc/<registry>` on the team's own remote. No branch points at it and no merge
  touches it. The ref holds a commit chain, the Registry's Ledger; each commit's tree records the
  counter, the Registry key and what the commit granted (Entry rows, the minted ids and titles,
  the minter's clone id and a per-mint nonce). The initial commit is byte-deterministic, so two
  clones initialising one Registry build the same object.
- **No two refs Tessera writes differ only in case** (decided on 2026-12-02; built on
  2026-12-02). git keeps a loose ref as a file named after it, so on a disk that folds case, the default on
  Windows and macOS, two ref names that differ only in case are one file, on a remote kept on such a disk and
  among a clone's mirrors alike: git refuses to create the second, `reference already exists`, or reads and writes
  the one file under both names. Every name Tessera writes is distinct under case folding by its grammar, never by
  a comparison made when it is written:

  | Refs | What varies | Its letters |
  |---|---|---|
  | `refs/tessera/alloc/<key>`, `refs/tessera/reset/<key>/<epoch>` | a Registry's key, an epoch | lower-case letters, digits and `-`; digits |
  | `refs/tessera/floor/<PREFIX>` | a prefix | upper-case letters and digits |
  | `refs/tessera/cleared` | nothing | |
  | a clone's mirrors under `refs/tessera/fetched/<R>/`, `fetched-reset/<R>/`, `fetched-floor/<R>/` and `fetched-cleared/<R>` | the remote's name, then the name mirrored | the remote's name is the user's, as under git's own `refs/remotes/<R>/` |

  Every fixed segment is lower-case, and within a family two names differ only by a part written in one case, so two
  names equal under case folding are equal.
  - **The rule binds every later grammar.** A Registry's key never admits an upper-case letter and a prefix never
    a lower-case one; a new family of refs names its variable part in one case, or is not added. A key and a prefix
    never share a family: a floor is named by its prefix under `floor/`, never beside the keys.
  - **Existing ledgers keep their names.** Every configuration schema since the first admits a key of lower-case
    letters, digits and `-` alone, and a prefix of upper-case letters and digits alone, so every Ledger and every
    floor a build ever wrote follows the rule already. None is renamed, and no build reads a ref under a name
    folded to another case.
  - **Not chosen: one case for every name**, a floor at `refs/tessera/floor/pln`. A build that looked for it there
    would read no floor an earlier build left: every purged number would be granted again, with no refusal.
    **Nor a comparison under case folding when a Registry is declared**: it would add a refusal to every writer of
    the configuration for what the two grammars already give.
  - **A ref another hand wrote is not covered.** A name under `refs/tessera/` that differs only in case from one
    Tessera writes is that name's own file wherever the disk folds case; ADR-13.2 states it for a floor.
  - **What breaks if this is wrong.** With two ledgers whose keys differed only in case, a clone on a disk that
    folds case holds one mirror file for both: its fetch of the ledgers fails, or one Registry's mint is built on
    the other's head. In Local mode on such a disk the two are one ref, one counter and one set of rows for two
    registries, and a number granted by one reads as the other's.
- **A mint wins by compare-and-swap and proves it by the read-back.** Fetch the Ledger, build the child
  commit, push it without force, then read the ref back: the mint is won only if the remote's Ledger holds the commit
  this engine built, the ref reading back as that commit or as a commit that descends from it. A head that descends
  from it is another clone's write, made on top of it between the push and the read-back: the grant is in the
  remote's Ledger, and the mint returns it. The push's exit status never decides. Only after a won
  mint is the Entry written, so a number is never on disk before it is owned; a won number whose
  Entry is never committed is a gap, never a reuse. A won number whose Entry cannot be written, on a full disk for
  instance, is refused `E-MINT-WRITE`, which names the number and what to write by hand (AC-631): said
  as an engine failure, it would leave its user a number they never saw, and a name bound to a row that no second mint
  can write.
- **Contention** (RUL-19, RUL-201): every request of one environment (ADR-3.2.2) waiting in the engine's queue when a
  cycle starts is granted in one Ledger commit (group commit), so a burst from one environment costs one push; a lost
  race is retried at once, and refused `E-ALLOC-CONTENTION` only once the retry budget has passed (30 s by default) and
  eight attempts have lost (*The bound*, below); the winner, not the loser, takes a random turn-taking wait, so a slower
  clone is not starved.
- **A push names the head it was built on, and a mint pushes first where its clone wrote the Ledger's last two
  commits** (decided on 2026-12-02; AC-471, AC-472, AC-473, AC-474, AC-475). Against a hosted remote a
  mint is three git operations, each a connection of its own: a fetch, the push and the read-back, 3.3 s at the
  median against GitHub, of which the fetch before the push is 0.7 s (section 4). The push and the read-back are
  the guarantee. The fetch is not: it only makes it likely that the push is built on the remote's head.
  - **The push is an exact compare-and-swap.** Every push of a Ledger commit names the commit its builder read on
    the remote: `git push --porcelain --force-with-lease=<ref>:<commit> <remote> <child>:<ref>`, the commit empty
    where the builder read no ref. git refuses it in the clone when the remote advertises another value, or none,
    and the remote refuses it when the ref moved after the advertisement. A mint, an act, a creation, a publication
    and a reset's epoch all push this way; a purge and a clear already do, and in Local mode every write already
    names its old value (`git update-ref <ref> <new> <old>`). The commit pushed descends from the commit named, so
    every push that lands is a fast-forward: naming the commit only refuses pushes a plain push makes, and `--force`
    stays written nowhere. The push a person runs from `E-ALLOC-REGRESSION`'s `next:` stays plain: that person has
    read the refusal.
    - **What a plain push accepts** (git 2.43.0, a bare repository on local disk, 2026-12-02). It is refused where
      the remote moved forward or aside. Where the remote's ref was forced back to an ancestor of the commit built
      on, it lands and moves the ref forward; where the ref was deleted, it lands and creates it. Both put back
      commits the remote had lost, with no word. A push that names its expected commit lands in one case, the
      remote holding that commit, and is `[rejected] (stale info)` in every other, the remote unchanged. A refused
      push reads the remote's advertisement, then sends no command and no pack.
    - **Why it is needed now.** A clone that fetched a moment ago hardly ever meets a ref forced back or deleted. A
      clone that pushes on the head it holds meets every change made since its last read, and cannot tell them
      apart: putting the ref back is right after an accident, and wrong after a purge, a clear, or a `git remote
      set-url` that points the name at a fork. Only a fetch tells, so the push must not land.
  - **When a mint pushes first.** `tessr mint` makes its push its first act on the remote, with no fetch before it,
    when all of these hold, each read in the clone:
    1. **The repository is in Remote mode**, and the request is neither `--provisional` nor `--plan`.
    2. **Every Ledger the clone holds stands at its High-water mark**: the head of each, in the Ledger view, is its
       mark's commit, a view ahead of its mark having moved the mark first (rule 2, below). A view behind its mark,
       a view of another history, a Ledger with no mark and a mark that does not move send the mint to its fetch,
       which refuses what it refuses today.
    3. **This clone wrote the head it builds on, and that head's parent**: both commits record its clone id. The head
       a clone holds is the remote's only while nobody else has written since its last read. Where *n* clones share a
       Registry evenly that holds for one mint in *n*, whatever their pace, and every other mint would cost a refused
       push more than one that fetches first. Two commits running by one clone are the evidence, held in the Ledger
       itself, that this clone is writing the Registry alone for now.
    4. **Its engine's last write of that Ledger ended at least as long ago as that write took.** A clone that
       pushed first in a series with no pause would start each push sooner after its read-back than another clone
       can fetch and push, and would starve it. So a clone never pushes sooner after its own read-back than the
       build does: it spends that time idle, or it spends it fetching. An engine that has written nothing since it
       started has nothing to wait out.
    5. **The convergence the mint runs would write nothing and refuse nothing**, planned on the Ledger view: every
       declared Registry has its Ledger there, each recording the declared prefix and the Horizon in force, none
       awaiting an adoption or a publication, every storage directory present, and no line of the Default branch's
       Moves file awaiting its record. Whatever convergence writes, it writes after a fetch.
    6. **Nothing refuses the request on that head.** A refusal that a fetch could lift is never printed by a mint
       that has not fetched: the mint fetches, and its refusal, if it stands, is computed on what the fetch brought.

    Every other command that writes a Ledger fetches first: an adoption, a retirement, a relink, `tessr sync`,
    convergence, a reset. Their plans read several ledgers and the Default branch, and their push is exact all the
    same.
  - **What the mint then runs.** The push, then the read-back, which is the fetch it always was: it brings the ledgers,
    the reset witnesses and the floors, checks every High-water mark, and decides the win from the head read back. The
    number, the output and the Entry file are those of a mint that fetched first. Where the remote refuses the push,
    nothing was written; the read-back is then the fetch a mint makes first, and the mint goes on from it as the build
    does: convergence on what it brought, its refusals, then the push and the read-back. A mint makes one push at most
    that no fetch of its own precedes. A mint that grants in several registries pushes first only where every one of
    them meets the conditions above, and that one push then carries every one of their commits (*One push for several
    ledgers*, below; RUL-207). Where one of them does not, the mint fetches first, and
    its one push carries them all. A mint that pushes first takes no
    turn-taking wait: condition 4 made it idle for a cycle, and no wait is longer.
  - **Never twice.** A number is granted by a Ledger commit `C` whose parent `P` holds the counter it counts from. The
    push asks the remote to move the ref from exactly `P` to `C`, and the mint is won only if the ref reads back as `C`
    or as a descendant of `C`. `C` holds a nonce drawn for this push, so no clone builds on `C` before the remote's ref
    was `C`: a head that descends from `C` proves that the push landed, as a head equal to `C` does. Every later commit
    counts from a counter at or above `C`'s, so none grants `C`'s numbers. A head that neither is `C` nor descends from
    it is a loss, whatever the push answered. The same reading decides every write of a Ledger: an act, a creation, the
    declaration of a name, a reset's epoch. A reset also creates its reset ref, which no other write moves: that ref
    must read back as the reset commit itself, and the Ledger ref as that commit or a commit that descends from it.
    Judged by identity, a reset that landed and was minted on before its read-back would be reported as landed in
    part, and its clone would not record it. So the remote's Ledger moves only from a head to a child computed on that head, and two
    children of one head cannot both land. What a clone believes about the remote decides which `P` it proposes, never
    what the remote accepts: a stale head, a head git wrote, another remote's head and a head the remote was forced back
    from are all refused, unless the remote holds exactly that commit, and then it is the remote's head, and a grant on
    it is right. The fetch before the push never was part of this: in a mint that fetches first too, the remote may move
    between the fetch and the push, and the push alone decides. Three sentences of this section are read with this one.
    "Fetch the Ledger", in the mint's own bullet above, describes the mint that does not push first. "Without force"
    means that no push lands but a fast-forward from the commit it names. And where the bullet on git's own fetch says
    that a grant is built on a head its command fetched, a first push is the one exception: it is built on a head the
    remote must hold.
  - **One push for several ledgers** (RUL-207; AC-535, AC-536).
    - **The step.** A command that writes several ledgers in one step builds one child commit per Ledger on the heads
      it read, and finds every refusal on those heads. It then pushes them in one `git push --porcelain`, which
      carries one `--force-with-lease=<ref>:<commit>` and one `<commit>:<ref>` per Ledger, and no `--atomic`, and
      reads them all back with one fetch. The steps are:
      - a mint whose requests span registries (*Contention*, below: group commit);
      - an adoption of files of several registries (ADR-5.2);
      - each step of `tessr sync`, and so of a validation, that writes ledgers: the drafted acts it records, the
        grants of drafts and `adopt` lines, the relinks, the moves, the removals. Each step is one push, and a step
        is built on what the read-back of the step before it brought.

      Convergence keeps one write per Ledger. Local mode keeps one `git update-ref` per Ledger, with its old value:
      it costs no round trip.
    - **Each Ledger is judged alone,** by *Never twice* above, applied to its own ref of the one read-back: landed
      when the ref reads back as its commit or as a descendant of it, lost otherwise. git's exit status says nothing
      about one ref, since a push of several refs exits non-zero when any one of them is refused. A ref that reads
      back at the head it was built on, after a push that exited non-zero, was refused by the remote (a ruleset, a
      hook), not lost to another clone. Such a ref is pushed once more (the amendment below), and the refusal of its
      last push, quoted from git's porcelain line for that ref, refuses the command, as it refuses a single write.
      *Amended* on 2026-12-15 (built on 2026-12-15, AC-520): **a refused write is pushed once more before it refuses.**
      A remote also refuses for a moment, with nothing landed: a bare repository served by Git for Windows 2.55.0
      answered `unable to migrate objects to permanent storage` to 6 of 600 concurrent pushes, its own `receive.autogc`
      removing a directory the push was moving objects into, and none on Linux git 2.56.1. So a write judged refused is
      pushed again at once, the same commit on the same lease, and judged as the first was; refused again, its own words
      refuse the command. The read-back decides, never git's words: the words only spare the second push where they
      already name a refusal that cannot pass, `E-ALLOC-REMOTE-RULESET` and `E-ALLOC-REMOTE-ARCHIVED`, and words a git
      release or a translated server writes otherwise cost one more push, never a wrong verdict. The second push is made
      only within the retry budget, and a lost race in it is retried as any other.
      - **Not chosen: a list of git's transient words.** The retry would stop, silently, the day a git release or a
        server's locale words the failure otherwise, and the list would grow with every transient refusal git has.
      - **Not chosen: retrying a refusal until the budget passes.** A ruleset that refuses every push would make each
        mint wait 30 s before its refusal.
      - **What breaks if this is wrong.** Without it, about one concurrent mint in a hundred to such a remote is
        refused although nothing blocked it; safe, since nothing is granted, but the user runs it again. With it, a
        refusal that always holds and whose words name no known code costs one more push, about a second against a
        hosted remote, before the same refusal. A transient refusal that strikes both pushes still refuses.

      *Amended* again on 2026-12-15 (built on 2026-12-15; AC-520, AC-246): **the second push belongs to its attempt,
      and a publication has it too.**
      - **"Within the retry budget" reads as within the attempt the bound counts** (*The bound*, below). The second
        push is made whatever time the write has taken: its two pushes are one attempt, and a race the second loses
        is one lost attempt. Only git's words and the mode spare it: words that name `E-ALLOC-REMOTE-RULESET` or
        `E-ALLOC-REMOTE-ARCHIVED`, and Local mode, which pushes nothing. Whether a refused write is pushed twice
        never depends on the clock.
      - **Not chosen: the seconds since the write's first push.** With `TESSR_MINT_RETRY_SECONDS` set to `0`, which
        bounds a write by its count of lost attempts alone (AC-520), no write would ever get its second push. And a
        write that has lost races for the whole budget, the write that meets concurrent pushes, would refuse at a
        transient refusal while a race it lost at the same moment is retried.
      - **A publication has it too.** `tessr setup converge` publishes a Local mode Ledger and its reset refs in one
        `--atomic` push judged by its own read-back (ADR-13.2). Where that read-back finds nothing landed and nothing
        moved, the same push, every ref on the same lease, is made once more at once and judged as the first was;
        refused again, its words refuse, and a ref moved is `E-ALLOC-PUBLISH` as before. The remote's refusal does
        not depend on which write it refuses, and nothing in a publication spares it: its pack carries a whole Local
        mode history.
      - **What breaks if this is wrong.** Gated by the seconds, a transient refusal ends a write that the bound would
        have kept retrying, and every write run with a budget of `0` loses the retry outright. Without it, a
        publication to such a remote is refused, safely since nothing landed, and run again by hand. With it, a
        refusal that always holds and whose words name no known code costs one more push per attempt, in a write
        whose attempts the bound already limits.
    - **After the read-back.** Each Ledger that landed is granted, and its files are written in key order: its
      drafts renamed, their Citations rewritten, the Moves file's lines it consumed deleted. The ledgers that lost are
      built again on the heads the read-back brought, every refusal found again on those heads, and pushed together
      in the next push. A Ledger that lands leaves the set. An attempt is one push and its read-back, so each Ledger
      still in the set has lost every attempt so far, and the bound is a single write's (*The bound*, below). The
      winner's wait is taken once, before the step's first fetch, at most the longest last cycle among its ledgers
      for which the evidence holds. Each Ledger a push carried records that attempt as its last write, as condition 4
      reads it.
    - **A refusal stops the command,** with no further push. The refusals are: the remote refusing a ref at its last
      push (*Each Ledger is judged alone*, above), a refusal found while building again on a new head (a final path that
      a file holds, a stated number granted meanwhile), `E-ALLOC-CONTENTION`, a regression the read-back found, a
      read-back that fails. The ledgers that landed stay granted, and their files are written before the refusal. The
      refusal's message ends `; already landed: <key> (<id>, <id>…)[; <key> (…)]…; not landed: <key>[, <key>]…`, each
      list in key order, either part left out when it is empty, the ids those the step granted or recorded in that
      Registry. A Ledger carried by a push whose read-back failed is named in neither part: the clone does not know
      whether it landed.
      - **What is named as landed is written, and nothing else is**, save a file that cannot be (AC-631). So it is where
        the read-back finds a regression, of the Ledger pushed or of another. The number is taken, and a mint has no
        next attempt: with no file, its document would be lost, title and all.
      - **After a read-back that fails, nothing is written and nothing is named as landed**, since a file could then
        stand under a number that another clone was given. The next `tessr sync`, validation or adoption finds what
        landed, as below. A mint has none: it is run again, and takes a new number. So its message names what the push
        may have taken, `; <id> may be taken, by commit <12 hex>`, with each id where `--also` gave several. Its `next:`
        is `if this clone should reach the remote, once it answers: <the mint as typed>; if you work offline: run the
        command again with --provisional`.
        - **What it leaves: a number with no document.** Where the first push landed, its number stays pending. Nobody
          else is given it, and no line asks for its document. The promise is that a number never has two documents, and
          the mint run again keeps it: it writes under the number that its own push took, never under a pending one.
        - **A name is not given twice.** Where the first push bound it, the mint run again is refused `E-NAME-TAKEN`.
          Where the Ledger says that this clone bound the name, and neither this tree nor the default branch declares
          it, the message of that refusal ends `; its row is <the row>`, and its `next:` is `if another branch or worktree
          of this clone declares it: cite <id> once the default branch declares it; if none does: write the row given
          above by hand in <file>`.
          Its aliases are those that the Ledger bound.
        - **Not chosen: to look for the pending number and write its document by hand.** A colleague's is pending too,
          and `tessr status` shows no title and no path for either, so one number could have two documents.
    - **The next attempt keeps what landed.** It is the command run again: `tessr sync`, or the validation's plan
      and its digest. It reads each Ledger as every sync reads one. A draft that a `map` file records keeps its
      number, and is renamed to it. An `adopt` line whose candidate a row binds is consumed. An act the Ledger holds
      is inert. A Ledger that landed therefore gets no commit, and only what did not land is granted, however the
      attempt before it ended, with no file written included.
    - **Never twice, and never lost, Ledger by Ledger.** No grant spans two ledgers: a draft, a candidate, an act and
      a name each belong to one Registry. So *Never twice* holds for each ref of the push on its own, and a landing
      in part is several single writes, some landed and some not. A grant would be lost only if a Ledger landed and
      no later attempt read it as landed. The `map` line, the row's locator and the recorded act are in the Ledger
      commit itself, so whatever reads the Ledger reads them.
    - **The interleavings.** Clone `a` writes `adr` and `tasks` in one step, `b` writes one of them:

      | What `b` does, and when | `adr` | `tasks` | `a`'s pushes, and its end |
      |---|---|---|---|
      | mints in `tasks` between `a`'s fetch and `a`'s push | landed | lost; built on `b`'s head, landed | 2; exit 0 |
      | mints in both, in the same window | lost, then landed | lost, then landed | 2, both in each; exit 0 |
      | mints on `a`'s commit of `adr` before `a`'s read-back | landed: a descendant | landed | 1; exit 0 |
      | mints in `tasks` before each of `a`'s pushes | landed at the first | lost eight times | 8; `E-ALLOC-CONTENTION` |
      | the remote refuses `tasks` alone | landed | refused twice, the second refusal's words quoted | 2, the second carrying `tasks` alone; `tasks` not granted |
      | mints in `tasks` so that its next number's final path is a file of `a`'s tree | landed | refused when built again | 1; `E-SYNC-CONFLICT` |
      | rewinds a third Ledger between `a`'s fetch and its read-back | landed | landed | 1; `E-ALLOC-REGRESSION` |
      | none; the read-back fails | landed, no file written | landed, no file written | 1; `E-ALLOC-REMOTE` |

      In each, the next attempt grants what the table leaves ungranted, and gives no Ledger that landed a commit.
    - **Why not `--atomic`.** It would keep RUL-67's order, at a price: a race lost in any one Ledger loses the
      step in all of them, so a step's chance of losing an attempt grows with its number of registries, and a
      validation that touches a busy Registry retries in every other. `--atomic` also does not cover a refusal made
      before the ref transaction (ADR-13.4), so the read-back would judge each ref all the same.
    - **What it saves.** Each Registry after the first cost a fetch, a push and a read-back, each a connection of its
      own: the three operations that are 96 % of section 4's 3.3 s mint against GitHub. With one push, a step's
      round trips are the same for one Registry and for many.
    - **What breaks if this is wrong.**
      - Judged from git's exit status, a Ledger that landed beside one that lost counts as lost. A mint built again
        grants its titles on the next numbers: the Ledger keeps rows of a grant no command returned, a number
        granted and lost to its user.
      - With `--atomic`, a validation over many registries loses to every mint made in any of them during its
        attempt, and is refused `E-ALLOC-CONTENTION` where one push per Ledger would have landed.
      - Without the next attempt reading the `map`, a draft whose Ledger landed in a landing in part takes a second
        number from the retry: one Entry, two numbers.
      - With the landed ledgers' files held back until every Ledger lands, a refused command leaves granted drafts
        under their Provisional ids, `E-CITE-STALE` until the next sync: nothing lost, and a red tree for no reason.
  - **The High-water mark's two rules stand, and gain a reader.** A mint is a command that reads the view, so rule 2
    moves the mark to a head git brought before the push is built on it, and a later rewind of that head is refused.
    Rule 1 keeps reading a view behind its mark at the mark, and such a view never carries a first push: built on
    it, a child of a head the remote was forced back to would land, in a clone that saw past it, and grant again
    the numbers that clone saw granted. The check a fetch makes is unchanged, and so is the place where
    `E-ALLOC-REGRESSION` fires. A push built on the mark is refused by a remote that holds an ancestor of it, no
    ref, or another history; the fetch that follows reads the refs as fetched and refuses the regression, with
    nothing written before it. A remote forced back and then restored, or a Ledger deleted and created again at the
    same commit, holds the commit named: the push lands on the head the remote holds, which is what every guard
    reads.
  - **Contention.**
    - **The bound** (decided on 2026-12-07; built on 2026-12-07; AC-520). One push that no fetch precedes, then
      the retries of a mint that fetches first, at once, each from what the last read-back brought. An attempt is
      one push and its read-back, with what the engine builds before them. A write that has just lost an attempt is
      refused `E-ALLOC-CONTENTION` once both of these hold, and goes on until they do:
      1. **the retry budget has passed**, 30 s by default (`TESSR_MINT_RETRY_SECONDS`), counted from that push, or
         from the start of the first attempt of a write that fetches first;
      2. **eight attempts have lost**, that push among them.

      A mint and an act retry by this rule. The two other writes of a Ledger have no race to retry: a creation that
      loses accepts the Ledger another clone created, and a publication that loses is refused `E-ALLOC-PUBLISH`, since
      it pushes a history it cannot build again on another head.
      - **Why both.** The refusal states a fact about the other clones, that they won every race for the whole
        budget, and that fact needs races. Seconds alone count the machine: a clone whose attempt takes 12.8 s is
        refused after 3 of them, where a clone against GitHub has 12, at the 2.6 s that section 4's mint leaves
        once its first fetch is taken off, and a clone against a bare repository on local disk has more than a
        hundred. Three lost races say little about the others: where 9 first attempts in 100 lose, three losses in
        a row happen by chance. The seconds stay, since a count alone refuses a clone on a fast machine within two
        seconds of a burst, which is the fixed count section 5 rejects. The count is a floor on the sample, never
        the limit.
      - **The figures** (2026-12-07, AC-8's two series). On a hosted Windows runner, one mint of 606 was refused
        after 3 lost attempts in 38.5 s, where the two clones' mints took 1.6 s and 3.0 s at the median. On a
        Windows 11 desk under load, two clones minting 50 each, an attempt took 7.3 s at the median and 11.5 s at
        most over 109 attempts, 9 of 100 first attempts lost, and every retry won. With one clone's engine run at
        a lower priority, over 26 mints, 6 first attempts lost and every retry won: 15 retries in all, none lost.
      - **Why eight.** Fifteen retries with no loss bound the rate at which a retry loses below 18 in 100, at 95 %.
        At that rate for every retry, and at 23 in 100 for the first attempt, the worst measured, eight losses in a
        row happen by chance in fewer than 2 mints in a million, about one run of AC-8 in 700. Eight is also below
        the 12 attempts the budget buys against GitHub, so the count decides nothing where an attempt takes less
        than 3.75 s: there the seconds decide, as before. The number came from these measurements, and changes by
        one.
      - **What it costs.** Where an attempt takes more than 3.75 s, a write that loses every race lasts eight
        attempts and no longer 30 s: 58 s at the desk's median, 102 s at 12.8 s each. Its clients are told while it
        lasts (ADR-3.4), so the answer bound no longer has to cover it.
      - **No setting.** The budget is the user's, since a contended remote is theirs to judge; the count has no
        variable, and a budget of 0 refuses at the eighth lost attempt.
      - **What it does not cure.** A clone that loses every race because another clone is several times faster and
        mints without a pause is refused after eight attempts, and its refusal is true. Only the wait below acts on
        that, and it is not changed here.
    - **A clone waits its turn only on evidence that another clone is writing now**: a read of the remote, a fetch or
      a read-back, brings a head that another clone granted and that the engine's previous read, less than the retry
      budget before, did not hold. For the budget after it, a mint that fetches and finds its own grant at the head
      takes the winner's wait. A lost push holds the evidence, since the mint's own fetch came just before it; a first
      push refused after a long idle does not, since the grant that beat it may be a week old. Taken from any head
      another clone granted, whatever its age, the evidence made a clone that mints three times in a row after one grant
      of a colleague's wait, and fetch a third time, on its second and its third mint (2, 3 and 3 fetches against a bare
      repository on local disk on 2026-12-02), which a model on GitHub's medians puts at 1.9 s each against
      a hosted remote.
    - **The wait itself is unchanged**: a random time of at most the last cycle, taken between two fetches. A cap
      on it is not ruled here. Two clones minting at once took 6.0 to 6.2 s a mint against GitHub
      (2026-12-02) and each completed its series; the same model makes two clones 21 % faster at a cap of 0.5 s, and
      refuses 2 % of the mints of three. The rule came from a measurement, and changes by one.
    - **Nor is the wait sized on the slower clone** (decided on 2026-12-07). The last cycle is the winner's own,
      the one cycle a clone can measure. A clone that keeps losing writes nothing to the remote, so the winner
      reads nothing of it: the only writes of another clone it could time are those that landed, which are the
      ones short enough to land. A wait sized on them would claim to cover a clone it cannot see. By the protocol
      alone, a retry lands when it is pushed before the winner's next push, which follows the last by one to two of
      the winner's cycles; this is a model, not a measurement. The measurement at hand does not accuse the wait:
      with one clone's engine at a lower priority (2026-12-07, the desk above), that clone was granted 12 of the 26
      mints and lost no retry. The question reopens on a measurement of two clones of unequal speed in which the
      slower one loses retries.
  - **The edges.**
    - **Local mode** has no fetch and no push: the write is `git update-ref` with its old value, as before.
    - **A fork, and several remotes.** A mint pushes to the remote `allocator.remote` names, on the view kept under
      that name. A fork's remote holds no Ledger, so its view holds none: the mint fetches, and `E-ALLOC-ABSENT`
      stands. A name with no view, a remote renamed or just added, fetches first. After a `git remote set-url` the
      view is the old URL's, and the new one refuses the push unless it holds that very commit.
    - **A remote that cannot be reached** is found by the push, then by the read-back. Its `E-ALLOC-REMOTE` is that of a
      read-back that fails (*A refusal stops the command*, above), since the push may have landed. A remote that does
      not answer costs two of git's waits, not one.
    - **Another Ledger's regression is found after the push**, by the read-back, where a mint that fetches first finds
      it before. The number is granted and its document written, then the mint is refused as that one is, its message
      ending `; already landed: <key> (<id>)`. So it is for a mint that fetches first, when a Ledger regresses between
      its fetch and its push. One number at most per clone and per regression: that Ledger then stands off its mark, and
      condition 2 sends every later mint to its fetch.
  - **The budget** (AC-475). A mint in daily use against a hosted remote takes at most 2.5 s at the median, in a clone
    that pushes first. Expected from GitHub's figures (2026-12-02, git 2.43.0 over HTTPS, a round trip of 24
    ms): 2.56 s, the 3.26 s of 31 traced mints less the 0.70 s of their first fetch; 2.50 s by the sum of the requests
    left; 2.59 s from the 40 untraced mints. The budget is met at the edge, or missed by up to 0.09 s, at that
    coordinate, and met by about 0.2 s where git sends no anonymous request (next). A mint whose first push is refused
    takes the 3.3 s of a mint that fetches first and a refused push more, about 0.5 s by its requests. None of these
    figures is measured: AC-475's test measures the first, with the setup the User guide recommends (next), the
    plain-HTTPS figure reported beside it.
  - **What the user can set** (UG-17.3). Over HTTPS, git first asks without credentials and is refused, once per
    operation: 0.14 s of each at the same coordinate. A remote reached over SSH, or `http.proactiveAuth` with git
    2.46 or later, removes that request. Tessera sets neither, each being the user's git configuration, and neither
    is measured.
  - **What breaks if this is wrong.**
    - With a plain push and no fetch before it, a clone restores a Ledger that a purge or a clear deleted, creates
      one on a fork, and puts a rewound one back unseen: `E-ALLOC-REGRESSION` never fires in the clone best placed
      to see it.
    - Built on a view behind its mark, a first push grants again numbers the clone saw granted.
    - Without condition 3, every clone of a shared Registry loses a push on most of its mints, and a mint costs
      more than one that fetches first.
    - Without condition 4, a clone minting in a loop keeps the others losing until they are refused
      `E-ALLOC-CONTENTION`.
    - Without the evidence, the daily mint the budget names waits its turn behind nobody.
    - With the budget counted in seconds alone, a clone is refused for its machine's speed: three lost races on a
      loaded runner, and a refusal that blames other clones for it.
    - With the count alone, a burst of a few seconds refuses a clone on a fast machine.
    - With eight too low, AC-8 fails on a slow runner with nobody starved; with eight too high, a clone that
      cannot win waits longer for a refusal that was already true.
    - With a win read by identity alone, a push that landed and was built upon before its read-back counts as lost:
      the Ledger keeps the rows of a grant no command returned, the mint takes other numbers, and a name's declaration
      is refused `E-NAME-TAKEN` against its own binding.
- **A high-water mark per clone.** Each clone keeps the last Ledger head it saw per Registry and refuses
  (`E-ALLOC-REGRESSION`) a remote head that is not it or a descendant: a deleted ref, a force-push or a counter that
  went backwards is refused. **Its `next:` never names a push that can drop a grant**: when the remote ref holds an
  ancestor of the last-seen head, it names, as the first of two routes, the plain push, never `--force`, that puts the
  last-seen head back, a fast-forward that git itself refuses if the ref moved since; when the ref is absent, it names
  no push, since another clone may have seen a later head (*A Ledger is put back on the same word*, below); when the
  remote head carries another history, holding commits the last-seen head lacks, it names, as the first of two routes,
  `tessr ledger reset <key> --plan`, which joins both histories and shows each number granted twice. A force-push there
  would delete the other history's grants, and the next mint would grant those numbers again: the one thing this ADR
  exists to prevent. A regression of any Ledger the clone saw refuses every side effect of that clone, in every
  Registry, until that Ledger is restored or reset: convergence covers every Registry, and its guards read every Ledger
  (the prefixes each records, the active rows of each undeclared one), so a Ledger that lost commits leaves no other
  grant trustworthy. `tessr ledger reset` does not converge, so it stays the way out. A declared Registry's ref holding
  anything but a Ledger, in a clone that never saw that Registry's Ledger, refuses only that Registry's side effects.
  A head that names another key than its ref's is a copy: it is never a mark (ADR-1.2). The mark is on the disk, `fsync`
  included, before the command that moved it answers: a clone that forgot a number it had told would give it again.
  - **A mark that cannot be written never hides a number, and is never passed over in silence** (AC-633).
    The read-back that judges a push also moves the mark. Where the mark cannot be written, on a full disk for
    instance, the push is judged all the same and the files of what landed are written. The command then stops at
    `E-ALLOC-MARK`, which names each number given and says that the mark is not written. A Ledger that lost the race is
    not built again: the refusal names it as not landed. Where nothing landed, the command is refused as the next one
    is, below. Where a file cannot be written either, both refusals are printed. The number is read in the refusal, so
    nobody asks for a second one, and an exit 0 would tell the user that a rewind past that number is refused, which
    nothing on the disk holds yet.
    - **The next command moves the mark before it fetches.** The read-back left the head in the clone's view, on the
      disk. A command that fetches first moves each mark to the view's head where that head descends from it, or where
      there is no mark, and while it cannot, it refuses before any fetch or push. So the clone gives no other number
      until the mark stands, and a Ledger rewound meanwhile is refused. The lazy fetch of `check`, `brief` and
      `resolve` is skipped instead, as one past its deadline is, and the read answers from the view.
    - **What is left.** Until then, a fetch of git's own, by the lines `tessr setup hooks` writes, can bring a rewound
      head over the view, and the clone then remembers neither. The `next:`, `tessr system fetch`, closes it at once.
      In Local mode the view is the Ledger's own ref, so a rewind of it before the next command is not seen. Where the
      read-back itself fails, git's own write of the view on a full disk among the causes, the clone does not know what
      landed and the refusal names no number: `tessr status` shows it pending once a fetch works.
    - **Not chosen: exit 0 with a line in the engine's log.** Nobody reads that line, and the protection against a
      number given twice would be off with no word of it.
- **`tessr system fetch` fetches the ledgers and the default branch in one run** (from a review of UG-20.1 and UG-19.2).
  It runs, in one `git fetch --prune --no-auto-maintenance --no-write-fetch-head <remote>` (ADR-29.2.5), the refspecs
  `tessr mint` fetches: each Ledger, the reset witnesses, the floors and the default branch (`+refs/heads/<default
  branch>:refs/remotes/<remote>/<default branch>`), the remote and the branch being the working tree's
  `allocator.remote` and `project.default_branch`, as every verb reads them. It then does what a mint does after its
  fetch and nothing more: each fetched Ledger head is checked against the clone's high-water mark (`E-ALLOC-REGRESSION`,
  which refuses and moves no mark to a head this fetch brought), and each mark moves to its head. It writes no Ledger,
  no file of the tree and no branch of the user's; it is a side effect on the engine's queue, so it never races a mint's
  own fetch. `tessr sync` and `tessr sync --plan` make the same fetch before anything else (ADR-26.2.7). `check`,
  `brief` and `resolve`, run from the command line, fetch the ledgers alone, at most once, when a judgement meets a
  number above the view or a Ledger it cannot read, and never the default branch (ADR-26.2.8). Every `next:` that asks
  for a refresh names `tessr sync --plan` (ADR-26.2.7).
  - **Why the default branch too.** One fetch reads the Desired state and the Ledgers at one moment, the property
    the Action's fetch rests on, and a number lands on the default branch only after its Ledger granted it, so a
    view fetched with the branch is never behind it: the view notice cannot follow a `tessr system fetch`. Fetching the
    Ledgers alone leaves the Desired state as last fetched, and the next `git pull` reopens the gap.
  - **What breaks if this is wrong.** The commonest `next:` a user meets stays three lines of refspecs that a person
    retypes, a typo in one of which fetches into a namespace no verb reads; and a fetch run by hand never checks the
    high-water mark, so a rewound Ledger enters the view unrefused, caught only at the next mint.
- **git's own fetch brings the ledgers, and the High-water mark keeps that safe** (decided on 2026-12-01, built on
  2026-12-02; AC-320, AC-11, AC-288, AC-354). After an ordinary `git pull`, a teammate's commit was refused for ids that exist: the
  pull brought the Default branch and left the Ledger view where it was, since the view moved only through a fetch
  Tessera makes, and the commit hook makes none (ADR-26.2.8). A number lands on the Default branch only after its Ledger
  granted it, so one fetch that brings both is never behind itself.
  - **The lines.** `tessr setup hooks`, and so `tessr init`, add four values of `remote.<R>.fetch` to the clone's own
    git configuration, `<R>` being the remote the working tree's `allocator.remote` names. Every fetch of the ledgers
    passes these four, byte for byte, in this order. `tessr system fetch` passes one more after them, for
    the remote's fingerprint, which no line of the configuration brings (ADR-30.2.1):

    ```
    +refs/tessera/alloc/*:refs/tessera/fetched/<R>/*
    +refs/tessera/reset/*:refs/tessera/fetched-reset/<R>/*
    +refs/tessera/floor/*:refs/tessera/fetched-floor/<R>/*
    +refs/tessera/cleared*:refs/tessera/fetched-cleared/<R>*
    ```

    From then on `git fetch`, `git fetch <R>`, `git pull` and `git remote update` bring the ledgers, the reset
    witnesses, the floors and the clear's witness into the view every command reads. All four are written, never the
    first alone: a view that holds a Ledger without the floor or the witness that explains it is a state no reader was
    written for. They are added after the values the remote already holds (`git config --local --add`), and no other
    value is read or changed.
  - **When it writes none.** In Local mode; when `<R>` is no remote of the clone; and when `remote.<R>.fetch` holds no
    value, since a first value would stop `git fetch <R>` from fetching the remote's branches.
  - **A line of Tessera's, and who keeps the lines right.** A line of Tessera's is a `fetch` value, of any remote, whose
    destination starts with `refs/tessera/fetched/`, `refs/tessera/fetched-reset/`, `refs/tessera/fetched-floor/` or
    `refs/tessera/fetched-cleared/`: no other tool reads those names. `tessr setup hooks` leaves the clone holding the
    four of `<R>` under `<R>`, and no other line of Tessera's. `tessr system fetch` and `tessr sync` do the same before
    they fetch, in a clone that holds at least one line of Tessera's; a clone that holds none was never given them, or
    its user removed them, and is left alone. A mint's fetch and the lazy fetch write no configuration. The repair is
    needed because `git remote rename` carries the lines to the new name unchanged, with a warning of git's: a pruning
    fetch of the renamed remote, when it holds no Ledger, then deletes the view of the old name (measured, git 2.43.0).
    The route `E-ALLOC-ABSENT` names (below) renames a remote and ends on `tessr system fetch`, so it ends with the
    lines right.
  - **What it prints.** After the hooks' lines, for the remote it writes: `wrote remote.<R>.fetch: 4 lines, so git fetch
    and git pull bring the ledgers`, the count that of the values added, `1 line` for one; `unchanged remote.<R>.fetch`
    when the four stand; `kept remote.<R>.fetch: it holds no value, and a first one would stop git fetch from fetching
    <R>'s branches` when it holds none. For each remote it takes a line of Tessera's from: `removed remote.<name>.fetch:
    <n> lines that fetched into another remote's ledger view`. `tessr system fetch` and `tessr sync` print the `wrote`
    and `removed` lines before `fetched from <R>`, and their plans print `would write` and `would remove` and change
    nothing (ADR-26.2.24.3). `--json` holds `"fetch"`: `{"remote", "wrote", "removed", "kept"}`, the values written and
    removed in full. When the view then holds no Ledger of a Registry the configuration declares, `tessr setup hooks`
    ends `next: tessr system fetch`, as `tessr status` does for a counter it prints `unknown`.
  - **What git does with them** (measured with git 2.43.0, in two clones of a bare remote). A fetch that names no
    refspec brings them. A fetch that names its own, as `git pull origin main` does, brings none, and the gate then
    answers as it does today. A fetch into these names overwrites a head with one that does not descend from it, with
    the `+` or without it; git's manual keeps its refusal of such an update to `refs/heads/` and `refs/tags/`. So the
    `+` changes nothing; it is written because Tessera's own fetch writes it, and one text stands in both places. git's
    fetch checks no High-water mark, prunes only where the user's git prunes, and is not atomic over the four.
  - **The mark keeps the view from going back, and follows it forward.** Tessera's own fetch forces the view too, and
    always has: what refuses a rewound Ledger is the mark (above), never the refspec. Two rules keep that true once git
    moves the view:
    1. **No answer rests on a Ledger that lacks a grant this clone saw** (AC-628). The view is what the last
       fetch left, and the mark is the newest head this clone saw. Where the clone holds a mark of the Registry, the two
       decide what a command reads:

       | The view's head | What a command reads |
       |---|---|
       | the mark, or a descendant of it | that head |
       | an ancestor of the mark, whose commit the clone holds | the Ledger at the mark, and its stamp names the mark. A fetch git started before a mint of this clone and ended after it leaves the view so, one commit back |
       | none, another history, or any head once git pruned the mark's commit | nothing: `E-ALLOC-REGRESSION` |

       - **The refusal is the reader's**, the one that a ref holding no Ledger head already meets: every command that
         reads the Ledger gives it, through every door, and `tessr status` prints `-` for the counter. A draft mint
         reads no Ledger, and is not refused; a reset, a rebuild of the marks and a clear read the refs as they stand,
         since they are what repairs or ends them.
       - **Every fetch leaves in the view what the remote serves**: git's own, a command's, and the session's
         (ADR-22.2.5). Tessera's then checks each head against its mark, and where it refuses one that lost
         grants, it moves no mark to a head it brought. So the second question is refused as the first was, offline and in
         a new engine too.
       - **A deletion is the exception for git's own fetch**, which removes the ref of a deleted Ledger only where git
         is told to prune. Without that, the view stays at the mark, and a read answers from it as in a clone that has
         not fetched: it rests on every grant this clone saw. Every fetch of Tessera's prunes, so the next one shows the
         deletion and refuses. A grant always rests on such a fetch, or on a push that lands only on the head at the
         mark, so no number is given twice. The four lines cannot ask git to prune: the setting is the whole remote's,
         and would delete the user's own remote-tracking branches.
       - **Its `next:` is the fetch**, `tessr system fetch`, since the Ledger may be repaired by now. That fetch, or the
         one the command makes itself (ADR-26.2.8), gives the refusal whose `next:` repairs the Ledger. In Local mode
         there is no fetch, and the `next:` is that repair.
       - **A remote that holds no Ledger may be a fork**, `gh repo fork` run in this clone or `origin` set to another
         URL. A push would copy the Ledger there, and both would give the next number. Or its Ledger was deleted, and
         another clone may have seen later numbers than this one. So where no floor and no witness records the Ledger's
         end, a fetch's refusal of an absent ref, and a reset's plan that has only that ref to put back, name two
         actions and no push: `if origin is a fork or a copy: git remote rename origin fork && git remote rename
         upstream origin && tessr system fetch; if its ledger was deleted, the owner of these numbers puts it back at a
         terminal: tessr setup converge`, or the reset's plan where git pruned `S`. The first is the route of
         `E-ALLOC-ABSENT` (below) where another remote of the clone holds the Ledger, else `tessr explain
         E-ALLOC-ABSENT`, which gives it. The other remote may be a backup, so it never decides alone.
       - **After a repair, nothing is left to clear**, in each clone whose grants the repair kept. The push that restores
         the mark, and the reset that joins both histories, leave a head at or after that clone's mark, and its next
         fetch ends the refusal.
       - **A head taken back on purpose is the owner's to say.** A forced push leaves nothing that tells a lost head
         from one that its owner took back, such as the adoption of a mistaken `9000-x.md`. A person or an agent who
         runs the push, or the reset, would then bring the mistake back for the whole team. So where the remote holds a
         Ledger, the `next:` is a choice (ADR-26.2.24.7). Behind the mark: `if the ledger lost this head, its owner
         restores it, and an agent stops and asks its user: git push origin <S>:refs/tessera/alloc/adr; if its owner
         took it back on purpose: run nothing, and take a fresh clone`. On another history, or where git pruned `S`:
         `if the ledger lost these numbers, its owner joins them, and an agent stops and asks its user: tessr ledger
         reset adr --plan; if its owner took them back on purpose: run nothing, and take a fresh clone`. In Local mode,
         no fresh clone holds another Ledger, and each `next:` is its first command alone.
       - **A clone whose grants the repair dropped stays refused.** `tessr ledger reset` in that clone joins what is
         missing. Who may not push has one way out, and each refusal of a mark that a fetch gives says it, a purge's
         (ADR-13.2) included, right after `or a descendant of it`: `; if you may not push, ask the repository's owner to
         repair it, and take a fresh clone if they leave it as it is`. `tessr ledger reset <key> --plan` needs no right
         to push: it lists what this clone saw and the remote lacks, which is what a fresh clone gives up.
       - **Reading at the mark is said.** `tessr check`, in every tree, and `tessr status` print, once per Ledger read so,
         `tessr: notice[ledger]: adr: this clone's view of the ledger, at <12 hex>, is behind the newest head this clone
         saw, <12 hex>, which this answer reads`, then `  next: tessr system fetch`, which levels a view that a
         late fetch left behind, and refuses a Ledger rewound on the remote. In Local mode, that `next:` is the
         `git update-ref` that puts the mark back. `--json`, and `check` through the MCP door, hold `"behind"`, a list of
         `{"registry", "view", "mark"}`, a key absent when no notice is printed.
       - **A clone of a remote switched to Local mode** reads its own refs in place of the view. It holds the marks of
         the remote's ledgers and no Ledger, so its reads are refused as for a deleted one. Its own marks may be behind
         the remote. So where the clone's view of a remote still holds the Ledger,
         `refs/tessera/fetched/<remote>/<key>`, the `next:` is the fetch that brings the remote's own head, one Registry
         at a time, `git fetch <remote> refs/tessera/alloc/<key>:refs/tessera/alloc/<key>`, and where no view does, the
         word below. The refusal reads no network, since a read gives it too. Judged as its initialisation, that Ledger
         would show a retired Entry as bound.
       - **What is no mark here.** A mark that a floor or the clear's witness covers (ADR-13.2) is dropped, as a fetch of
         Tessera's drops it. A Ledger this clone has yet to publish is judged by its publication.
    2. **A head a command read is a head the clone saw.** A command that reads a view head descending from its mark, or
       the head of a Ledger with no mark, moves the mark to it before it answers; a mark never moves to a head that does
       not descend from it, so a move that arrives after a fetch took the mark further changes nothing. **A mark moves
       under a lock of its own, never on the serial queue**: the lock is in the engine's memory, the one process that
       writes the file. It is held to read the High-water file and to write it, and never while a git runs. So no read
       waits for a fetch that a dead remote holds: on the queue, a `tessr status` waited 37 s behind one (2026-12-24).
       Under that lock, a read writes a mark only where the file still holds the one it judged by. A fetch judges its
       heads by the marks that stood when it began. Where one moved while it ran, and the head it brought is not at or
       after the new mark, the command fetches again, before it grants or refuses: the first answer may be older than
       the mark, on a remote that lost nothing. It compares once more under the lock before it writes a mark, and
       fetches again where one moved by then.
       - **A read whose mark moved meanwhile judges the head that it read again, by the new mark**, before it answers. It
         moves that mark to the head, or leaves it where it is at or after the head. Where neither descends from the
         other, the read is refused as rule 1 refuses one. Where the mark is gone, its Ledger was ended, and the read
         leaves it so. Otherwise the read tells a number that no mark holds, and a mint on a remote rewound meanwhile is
         not refused. It passes over that number while git still holds the head that gave it (*A Ledger head that git
         holds is on record too*, below), and gives it again after that.
       - **A side effect is judged in the same way, and its refusal names what landed.** The mark can go to another
         history after the act has landed. The command reads the view again, on a head that git has just brought. The
         remote is then rewound, git brings another head, and another command reads that one. The files of what landed
         are written first, as after any push (*A refusal stops the command*, above). The refusal is then
         `E-ALLOC-REGRESSION`, and its message ends `; already landed: <key> (<id>, <id>…)`, for one Ledger as for
         several. Where the command pushed nothing and wrote files, it ends `; already written: <path>`, or `; already
         written: <n> files` for several. Where it did neither, it is refused as a read is. Its `next:` is rule 1's, and
         never sends a mint again, which would take a second number. An exit 0 would say that this clone refuses a
         remote rewound past the numbers it told.
       - **A reset that landed moves the mark to its own commit in two cases alone**, judged under the lock, and again
         where the mark moves before the write:
         - the mark is still the one that the plan of its apply read, or there is none and that plan read none. The
           commit may then not descend from it, as where git threw the mark's commit away: the reset's floor is at or
           above the mark's counter (ADR-13.2);
         - the commit descends from the mark, which a read moved meanwhile to a head that the reset joins.

         A mark that is at the commit or after it stays: another clone was given a number on the reset, and a read here
         told it. A mark that is gone stays so, as for a read. On any other history the mark stays too, and the reset is
         refused as a side effect is, its message ending `; already landed: <key> (reset at <12 hex>)`. The clone's view
         can be left at the reset's commit, behind the mark, and a read then answers from the mark (rule 1).
         **What breaks if this is wrong:** the reset puts the mark back behind a number that a read told, and a remote
         rewound to the reset is refused no more.
       - **A purge that landed ends the mark in two cases alone**, judged the same way: the mark is still the one that its
         plan read, or it is at or before the head that the purge deleted, whose numbers the floor holds. A mark that a
         read moved past that head stays, since the floor holds no number that this read told. **What breaks if this is
         wrong:** no mark is left, and a number that a read told is given again.
       - **No count ends these fetches**, since each needs a mark that moved during the one before. The command's own
         deadline does. Past the 5 s of a lazy fetch or of a session's, a read answers as after any fetch that ran out
         of time (ADR-26.2.8, ADR-22.2.5). Any other command waits as long as its client does (ADR-3.4), and a fetch
         that begins again is no progress to that client: the user reads `E-ENGINE-LOST`, whose `next` stops the engine,
         then names the state to read before the command is run again.
       - **What it leaves: a push on a remote rewound meanwhile.** Git's own fetch can bring the clone a newer head
         between a mint's check and its read-back. Where the remote was then rewound, the push can land with a number
         that this head had given. The read-back refuses it `E-ALLOC-REGRESSION`, naming the number that landed, and the
         reset's plan lists each number granted twice (ADR-13.2). To read the mark again just before the push would not
         close it, since the head can come during the push.

       A command that fetches before it reads moves the marks so first, to the heads that its view holds: git's own fetch
       brought them, and the command's may prune or replace them. They stay there where that fetch is then refused,
       since the clone saw those heads and must never grant their numbers again. A plan moves none (ADR-26.2.24.3). Nor
       does a command, while a line of Tessera's stands under another remote or names another remote's view: the view
       may then hold what that remote served, and a mark set from it would make `E-ALLOC-REGRESSION` name a push of that
       remote's head.

    The check a fetch of Tessera's makes is unchanged. It reads the refs as fetched, never by rule 1: a remote head
    behind the mark is `E-ALLOC-REGRESSION`. The commands that repair a Ledger or a mark read the refs as they stand
    too: `tessr ledger reset`, `tessr ledger restore`, `tessr system fetch --rebuild-marks` and `tessr setup clear`.
    Rule 2 is a command's: the MCP door and the language server read by rule 1 and move no mark.
  - **Never twice.** A number is granted only by a command that makes its own fetch, checks the fetched head against
    the mark, builds on that head, pushes without force and reads the remote back (above), or by a mint that pushes
    first on the head at its mark, which lands only where the remote holds that very commit (section 2, *When a mint
    pushes first*). None of them reads a configuration line or trusts a head git wrote. The lines change what a command
    reads, never what a grant is built on; rule 2 adds heads to those a clone refuses to see rewound, and removes none.
  - **Offline, forks, CI, a user's own edits, and a clear.**
    - The commit hook reads the network only before it refuses a commit for numbers above the view (ADR-26.2.8). With
      the lines it judges, offline, whatever the last pull brought; until now it refused that until a fetch of
      Tessera's.
    - In a fork whose remote holds no Ledger the lines match no ref and bring nothing, and the fork's route (below) is
      unchanged. In a clone of several remotes, `<R>` alone carries lines.
    - CI clones afresh, holds no line, and keeps `tessr system fetch` then `check --fetched` (ADR-26.2.10). `--fetched`
      still states a fetch Tessera made, and a `next:` that asks for a refresh still names `tessr system fetch`: it
      fetches the Default branch too, prunes, moves the view whole and checks every mark.
    - The lines are Tessera's, as a hook it wrote is: the next `tessr setup hooks` replaces one that was edited and
      writes one that was removed. A user who wants none removes them and runs no `tessr setup hooks`; nothing else adds
      them. Every other `fetch` value is the user's, and is never read.
    - `tessr setup clear` removes every line of Tessera's, in the clone's part, each listed by its plan as `remove
      remote.<name>.fetch <value>, which tessr setup hooks wrote`, and by its run as `removed remote.<name>.fetch
      <value>` (ADR-13.2). Left in place, the next `git fetch` would bring the clear's witness back under
      `refs/tessera/`, into a clone that was cleared.
  - **Stated limits.** A fetch that names its own refspec brings no Ledger. A Ledger deleted, by a purge, a clear or by
    hand, stays in the view of a clone whose git does not prune, until a fetch of Tessera's (rule 1). Between a `git
    remote rename` and the next `tessr system fetch`, `tessr sync` or `tessr setup hooks`, a fetch of the renamed remote
    writes or prunes the view of its old name: rule 2 moves no mark there, and a view left with no Ledger is
    `E-CHECK-LEDGER`, whose `next:` is the fetch.
  - **What breaks if this is wrong.**
    - Without the lines, a teammate's first commit after a pull that brought a new id is refused, and the language
      server and the MCP door, which never fetch, show ids the Default branch holds as unknown.
    - With lines that name the ledgers alone, a view holds a Ledger its floor or its witness no longer explains.
    - With lines that fetch into `refs/tessera/alloc/`, git writes what every reader takes for this clone's own Ledger
      awaiting publication, and `tessr setup converge` tries to publish it.
    - Without rule 1, a stale fetch hides a number the clone itself was granted, and a gate passes on the Ledger that the
      run before it refused. Where the remote holds another history, `check` even tells the user to relink their
      document to a number that another clone gave to another one.
    - Without rule 2, a clone whose commits passed on a head git brought never refuses that head's rewind, and its next
      mint grants again the numbers the lost commits held: more clones would stand in the limit section 4 states than
      stand in it today.
- **A draft is explicit, and only `sync` makes it final** (RUL-10, RUL-153).
  - A mint against an unreachable declared remote refuses (`E-ALLOC-REMOTE`) unless `--provisional` is
    passed. With a reachable remote, or in Local mode, `--provisional` is the explicit choice to refactor.
    Either way the mint grants a Provisional id (`<PREFIX>-draft-<clone6>-<k>`), which cannot be mistaken
    for a final one, and grants no number. It writes no ref of the remote: it creates, publishes and stamps no
    Ledger. Drafting before a Registry's first grant therefore leaves the shared Ledgers as they were.
  - **A draft mint reads nothing from the remote** (RUL-207; AC-534).
    `tessr mint --provisional`, and every mint of a tree that drafts (ADR-34.2.9), runs no git command against the
    remote, whether the remote answers or not: no fetch, no push, no `ls-remote`. It moves no fetched ref and no
    High-water mark. Its Provisional id depends on the configuration and on the clone's next `k` alone, and every
    refusal it gives is computed on the clone's own refs, as a drafted name's declaration computes its own.
    - **Why.** A draft grants nothing, so no read of a Ledger changes what it returns. The fetch it made bought one
      refusal, a Ledger regressed on the remote, for one round trip: the fetch before a push, 0.7 s of section 4's
      mint against GitHub. The validation fetches every Ledger before it grants anything, and refuses that
      regression there, before any number is granted. A draft minted while the remote is unreachable never had that
      refusal either.
    - **What breaks if this is wrong.** A user drafts on a clone whose remote Ledger was rewound, and learns of it
      at the validation instead of at the first draft. No number is granted twice and none is lost, since a draft
      grants none. The validation's `E-ALLOC-REGRESSION` names the head and the `next:` the draft mint would have
      named.
  - A mint never finalises a draft, and a draft never blocks a mint.
  - `sync`, after its fetch, grants each Provisional id the working tree states the next number of its Registry. It renames the
    draft's file, rewrites its id line, rewrites every Citation of it with the exact-token rewriter, and
    rewrites every markdown link that resolves to the file it renames, as `tessr registry move` does (RUL-125). The
    same Ledger commit records the pair in the Ledger's `map` file, as the line
    `draft\t<Provisional id>\t<final id>`, which every later commit carries.
  - **The user chooses the order.** Within a Registry, sync grants first what the tree's moves file lists, in
    the order of its lines: a `draft` line names a Provisional id, and an `adopt` line names a candidate,
    file or row, that sync adopts in its turn. It grants the drafts no line lists after them, by clone part,
    then by `k`. A candidate whose file name states a number keeps it, as `tessr adopt` gives it, and the others
    take consecutive numbers around it. Each Registry is granted whole or not at all, in one Ledger commit: every refusal sync can
    find, a final path taken included, is found before that commit is pushed, so a refusal never leaves a
    later draft numbered ahead of an earlier one. A Registry with no Ledger yet needs the word below first, so in a
    Registry where nothing was adopted the first line takes `counter_start`. Sync deletes each `draft` and `adopt` line
    it consumes, and no other byte of the moves file.
  - **`sync --plan` is the review.** It writes nothing, and lists every grant in grant order with the final id
    it would get at the Ledger heads it read, and every Citation and link it would rewrite. `sync` applies
    whatever the plan is then, and prints each grant it makes (ADR-26.2.7).
  - **A `map` line is a draft's where the title or the place its number was given under is that draft's.** A draft is
    then granted once, whichever clone syncs it and on whichever branch. One Provisional id can name two documents: `k`
    counts again in a clone put back from a backup, or whose `provisional.json` was deleted, and machines started from
    one image that holds a clone share its clone part. Read by the id alone, the second document takes the first one's
    number.
    - **What is compared.** The Ledger commit that gave the number states the title of a mint, in its `mint <n> <title>`
      line, and the place of a drafted adoption, in the row it writes. The `title` line of an adoption (ADR-5.2) is not
      read here: a file drafted for adoption is told by its place alone. The draft is the same one where the line that
      states its id has that title or that place, now or in an earlier state. That line is the first of a draft's file,
      a row, or a `draft` line of the Moves file. Its earlier states are read by following that line back from `HEAD`:
      at each commit that touches its file, to the first parent that holds the line as it stands, else to the first that
      holds a line of that id, and no further where none does. A merge is so followed into the branch that brought the
      line, and never into one that brought another document under the id. So a draft retitled, or a file moved, after
      another clone validated it keeps its number, on a branch that merged the change too. A number whose title or place
      no reachable commit of the Ledger states is the draft's.
    - **What follows.** Any other draft is one that no `map` records. `tessr check` reads it so, a Citation of its id in
      its tree is a Citation of it, and `tessr sync` gives it a new number and adds a second `map` line for that id.
      Nobody is asked, and nothing is refused.
    - **A number that the Ledger released is no draft's.** Its `map` line is not obeyed: the draft that states the id
      takes a new number, as a released document does (ADR-13.2). Where the id has another number, that one alone is
      offered for a Citation.
    - **Two numbers for one id are a choice.** In a tree that states no draft of the id, a Citation of it may mean
      either document, and no input says which. It is `E-CITE-STALE`, its message naming each number with its title, its
      `next:` one rewrite per number, each after its condition. `tessr fix` and `tessr sync` rewrite nothing there.

      ```
      tessr: error[E-CITE-STALE]: notes.md:3:5: DEC-draft-3f9a1c-1 is a provisional id two documents had: DEC-1, "Cache reads"; DEC-2, "Shard writes"; expected an id of one document, found DEC-draft-3f9a1c-1.
        next: rewrite it as DEC-1 if it means "Cache reads"; or rewrite it as DEC-2 if it means "Shard writes"
      ```
    - **It errs towards a gap.** A draft retitled where this clone cannot see it, in a shallow clone or before its first
      commit, takes a second number: the first is given to nobody else.
    - **Beside a file no commit holds, it refuses.** Where a row that this id was granted records a path whose file
      `HEAD` does not hold, a run stopped before it deleted the draft left it there, or a person has not committed the
      first of two documents: the clone cannot tell which. The run is refused `E-SYNC-CONFLICT` before any grant, and
      both files stay.
    - **What it costs.** Nothing where the tree states no draft whose id a `map` holds, which is every run but the one
      after another clone's validation. There, one walk of that Ledger's commits per such draft, and one `git log` of
      the file that states its id, and one batch read of its versions, where the title or the place differs.
  - **A draft file is deleted last** (AC-630). The grant is on the remote before any file is written, so the
    draft file is the only copy of its document until its final file is whole. Once a Registry's commit landed, sync
    writes that Registry's files in this order: every final file, or the file that holds the Registry's rows, then
    every other file whose Citations or links it rewrites, then the Moves file, then it deletes the Registry's draft
    files. A step that fails stops it there, `E-SYNC-CONFLICT`.
    - **What breaks if this is wrong.** Deleted as soon as its final file is created, a draft whose final file was cut
      short is in no file. Deleted before the links to it are rewritten, it leaves links no later sync repairs.
  - **A sync or a validation killed after a grant ends at its next run** (AC-630). At the final path of a
    draft the `map` file records, a file that is empty, or that holds byte for byte what the run would write there, is
    its own work: it completes the file, goes on, and deletes the draft file. The two are compared once every
    Provisional id that a `map` file gives one final id, and every link to a file named after one, is rewritten in both,
    so a draft already deleted changes nothing. Any other file there is `E-SYNC-CONFLICT`.
    - **The validation judges the draft, as the run will leave it.** Where a draft file and a final file that is such
      work both stand, `E-DRAFT-FINDINGS` (ADR-34.2.11.1) counts the draft file's findings and not the final file's:
      the two hold the same text, so no finding is lost. A Citation of a Provisional id that a `map` file gives one
      final id, and that the tree states no draft of, is judged as a Citation of that final id, since the run rewrites
      it. A link to a file named after one is judged as a link to its final file only in a draft file that stands
      beside its final file, which the run deletes: in any other file no run repairs that link, so it is a dead link. A
      Citation of a final id, or a link to a final file, that the run has yet to write, as `tessr fix` leaves one
      between two runs, is judged against its draft. A `draft` line of the Moves file naming a Provisional id that a
      `map` file holds, and that the tree states no draft of, is not counted, and the run deletes it. So a draft
      already deleted, or a row already rewritten, refuses nothing, and a section or a file that does not exist still
      does. A file at a final path that is not such work is refused `E-SYNC-CONFLICT` before anything is judged.
  - A Citation of a Provisional id the `map` file holds is `E-CITE-STALE` in every tree that states no other draft of
    that id, with the rewrite to its final id, or the choice above where it has two.
  - **A Provisional id is written in its Registry's declared prefix**, the one `mint --provisional` uses. A
    draft-shaped token in a former prefix of the Registry (ADR-1.2) is a token in a former prefix, as ADR-7.2 reads
    every one: `E-CITE-STALE`, the draft's own first line included, with one rewrite, the final id in the declared
    prefix when the `map` file holds the draft, and otherwise the same Provisional id in the declared prefix. The
    `map` file is read with each former prefix of its Registry as the declared one, on both sides of a line, so a
    prefix change orphans no recorded draft; a file named after a Provisional id in a former prefix is that draft's
    file, and a row carrying one is that draft's row, as every name and row id the tool numbers reads a former
    prefix as the declared one. In a prefix two Ledgers own, the `map` files decide first: a draft one Ledger's
    `map` records has its one rewrite, the final id; a draft none records offers one rewrite per owner, the draft in
    each declared prefix, for a person to choose. `resolve` and `brief` refuse a Provisional id typed in a former
    prefix with that rewrite, as they refuse every address typed in one. `sync` and `tessr fix`
    make these rewrites as they make every `E-CITE-STALE` rewrite that is the only one offered; a token in a prefix
    two Ledgers own offers a choice, and neither rewrites it.
  - The tree and the Ledger's `map` file are a draft's whole state; the clone records only its next `k`. A text-keyed
    row states no id, so its draft is the `adopt` line `mint --provisional` writes for it, and `tessr adopt
    --provisional` writes the same line for any candidate. Every clone that holds the line sees the draft.
  - A draft file, or a row carrying a Provisional id, is a draft in every tree, whichever clone minted it:
    never a candidate for adoption, never `E-ENTRY-UNREGISTERED`. Its first line is judged as a Citation of
    its own id; once the `map` file holds that id, it is `E-CITE-STALE` with `next: tessr sync`, since the fix
    renames the file rather than rewriting one token. A candidate an `adopt` line names stays a candidate,
    `E-ENTRY-UNREGISTERED` in a staged or committed tree with `next: tessr sync`, until sync adopts it.
  - **A draft may be committed on a branch** other than the default branch (RUL-153). There, `check --tree
    staged` reports the drafts it holds as one `notice[draft]`, counted, and judges the rest; the commit hook
    prints the notice and passes when nothing else is refused. On the default branch, with `HEAD` detached, and
    in a check of a commit, as CI runs on a pull request, each draft stays refused, so a draft lands only through
    `tessr sync`.
- **Local mode** (RUL-11): a repository with no remote keeps its ledgers locally, this clone being the authority, the
  engine's serial queue making each update atomic. When a remote is declared, `setup converge` publishes each local
  Ledger unchanged (same commits, same numbers), with the floors and the clear's witness that Local mode wrote
  (ADR-13.2); a remote holding another history of the same Registry is refused (`E-ALLOC-PUBLISH`), never merged.
- **Every row records its grant date** (RUL-113): a `granted` file in every Ledger
  commit, one UTC calendar day per row, the input of `tessr status`'s age notice (ADR-1, ADR-16). A mint
  records the minting clone's day, read once per group commit: the one wall-clock read of a Ledger write,
  a recorded fact like the nonce, never a computation a read repeats. The rows a Ledger's creation adopts
  record the committer day of the default-branch commit the adoption reads (ADR-5), so the initial commit
  stays a function of the Desired state; an explicit `adopt` records the adopting clone's day. A head with
  rows and no `granted` file is no Ledger head (ADR-1.2, nothing kept for compatibility before the first
  release). Commit dates stay `0 +0000`.
  - **A `granted` file that does not date each row once is no Ledger head either.** Decided and built on
    2026-11-26. A commit whose `granted` file leaves a row out, dates a number twice, or dates a number that is no row of
    its `entries` is refused where a head with no `granted` file is: by the one reader of a head, `E-ALLOC-REGRESSION`
    at its ref, naming it no Tessera ledger commit, in every command that reads that Ledger, and no other Registry
    is refused for it. The order of the lines is not judged: it changes no reading. No reader gives a row a day
    its Ledger does not record. The day a reset derives from the Default branch's history stays what it was
    written for, a number the reset itself releases as unknown, which no parent holds; the reset then records it.
    - **Why not read a missing day as the tip's.** A grant day is a recorded fact (above). Derived at each read,
      it would move with the Default branch, so two answers stamped with the same Ledger heads would state two
      days for one row.
    - **What breaks if this is wrong.** Accepted, such a head is read without a word, and the next mint of its
      Registry stops on `E-ENGINE-INTERNAL`, exit 2, in place of a refusal, since a Ledger write carries every
      row's day and finds none. Refused, a head Tessera did not write stops its Registry until its ref is restored, which
      is what `E-ALLOC-REGRESSION` asks; Tessera writes no such head, and none of the 1,208 commits of this
      repository's ten ledgers holds a `granted` file that departs from its rows.
- **No Ledger starts without a person's word** (AC-627, AC-460): a repository's first or a later one, on a
  remote or in Local mode, whatever the evidence. A missing Ledger was never started, or stayed on the remote a fork or a
  copy came from, or was deleted, and nothing in a clone tells the three apart. In the last two, a new one gives again,
  in silence, each number that no file holds. Whoever owns the numbers knows, so that person is asked, once per Ledger.
  - **Missing** means that, after the run's own fetch, the remote holds no ref `refs/tessera/alloc/<key>`, and the
    clone none that waits to be published; in Local mode, that the clone holds none. A Ledger that waits is published
    with no question: it got its word when it started. It waits until its first publication only. Where this clone
    holds a High-water mark of the Registry and no Ledger that waits, the Ledger existed: the refusal is
    `E-ALLOC-REGRESSION`, as above, and the word asked is the one that puts it back (below).
    - **A Ledger that was published waits no more**, whatever became of it on the remote since. So the clone's own
      ref, `refs/tessera/alloc/<key>`, is deleted once a read-back or a fetch shows the remote's Ledger at or after
      it. Where a clone still holds that ref, a run asks first whether its view of the remote, before its own fetch
      prunes it, holds the Ledger at or after it: if so, it was published: the run moves the mark to that view as rule
      2 says, a plan excepted, and deletes the clone's own ref before its fetch, a `--plan` too. The mark alone does
      not tell, since Local mode moves it too.
    - **What breaks if this is wrong.** A clone published `DEC-1` from Local mode, another was given `DEC-2`, and the
      remote's Ledger was deleted. The first one's ref still looked like a Ledger that waits: a plain mint put it back
      with no question, and gave `DEC-2` again.
  - **Three commands ask, at a terminal**: `tessr init` and `tessr setup converge` for each declared Registry whose
    Ledger is missing, `tessr draft stop` for those it would write in. One question names them all, in key order, the
    Global registry last. `y`, in either case, starts them all; any other answer, `yes` included, starts none:

    ```
    origin (https://github.com/acme/acme.git) holds no ledger of adr, notes. Start their numbers there? Answer no in a fork or a copy, or while a clone may hold a lost ledger: a new one gives its numbers again. Only the owner of these numbers answers: an agent stops and asks its user. [y/N]
    ```

    It is printed on standard error, and asked where standard input and standard error are terminals, so `tessr init >
    /dev/null` asks too. The URL is git's, without its credentials. In Local mode it reads `this clone holds` and `Start
    their numbers here?`. It says who answers because an agent may hold a pseudo-terminal, and the block that `tessr
    setup agents` writes says the same (ADR-34.2.11.8). The `--plan` of each prints `would ask: ` and the question, then
    the lines of a run answered `y`. A Ledger that another clone starts while the question waits is used as it stands.
  - **`tessr init` never stops for it.** With no terminal, with `--json` or `--defaults`, or on another answer than `y`,
    it does the rest, the hooks included, exits 0, and prints the refusal below as `notice[ledger]`: which registries
    wait, and who starts them. So it does where the numbers are taken (below), and in a tree that drafts, where it asks
    nothing and its plan prints the notice, since the validation starts a Ledger there (ADR-34.2.9). A teammate or CI
    sets up a clone whatever waits.
  - **Everywhere else, a refusal**: for the two others with no terminal, or on another answer than `y`, and for every
    other command that would write in the Registry, its `--plan` included. `tessr setup converge` converges the other
    registries first, then exits 1, since what it was asked is not done:

    ```
    tessr: error[E-ALLOC-ABSENT]: refs/tessera/alloc/adr: origin holds no ledger of adr, and nothing here shows that these numbers are new: ask the repository's owner; expected a ledger of adr on origin, found no ref of adr on origin.
      next: if a ledger ever gave numbers of adr: tessr explain E-ALLOC-ABSENT; if none did, the owner of these numbers starts one at a terminal: tessr setup converge
    ```

    Where that run published or wrote something first, the message ends with it, `; already landed: wip, floor DEC at
    2`: the ledgers in key order, the floors, then `the clear's witness`.

    Several are named as in the question, the refusal located at the first. In a tree that drafts, which refuses `tessr
    setup converge` (ADR-34.2.9), the command named is `tessr draft stop --plan`, by `tessr sync` too. An act with
    `--now` never meets this refusal there: it is refused first, `E-DRAFT-SHARED`, its `next:` the same command without
    `--now`.
  - **The word, typed.** `tessr setup converge --new-ledger <key>`, repeatable, is how an agent, a script or CI passes on
    what the owner said. It speaks for the Registry it names alone, and a run that lacks the word for another starts
    none. For a Registry that has its Ledger, it is refused `E-CLI-USAGE` before anything is written: a script that keeps
    the option fails at its second run, so none is left to start a Ledger the day one is lost. No `next:`, no `tessr
    explain`, no example, case or guide step names the option, since an agent runs what they print and would give the
    word by habit. The help of `tessr setup converge`, UGD-15.10 and UGD-17.7 document it.
  - **It holds up one Registry.** A command that writes in another one goes on, and so do `tessr sync` and the commit
    hook where they have nothing to write in this one. No tree is refused for it: a read judges the missing Ledger as its
    initialisation (ADR-8.2), and a `next:` that names `tessr setup converge` starts nothing by itself. A `next:` that
    lands a declaration names it right before the adoption or the mint that ends the line, which would be refused
    (ADR-26.2.19, ADR-32.2.11). It ends the line of a Global registry whose file holds rows, since it binds them. The
    line names none for a Global registry with no row yet, and none in a tree that drafts.
  - **Nothing else starts numbers, so nothing else asks.** A second clone reads the Ledger the first one started. A draft
    writes none, and a Registry that only a branch declares has none until its declaration lands (ADR-1.2). A schema
    bump, and a new prefix, title, folder or template, keep the Registry's key, so its Ledger, and a key is never renamed
    (ADR-1.2). A Scope is read from its own repository, and has no Ledger in this one.
  - **A Ledger is put back on the same word** (AC-627). What a clone can put back is the head it last saw.
    From a clone that was behind, that head is an old one, and the next grant gives again what the others saw given.
    Nothing in the clone shows it, so no line prints that push. `tessr setup converge` and `tessr draft stop` ask, for
    every such Ledger at once, whatever they write in, since one regression stops every write, and before the question
    above:

    ```
    origin (https://github.com/acme/acme.git) no longer holds the ledger of adr, which this clone saw up to ADR-7, given on 2026-12-20. Put it back as this clone saw it? Answer no in a fork or a copy, or where another clone saw a later number, as tessr setup converge --plan prints it there: put it back from that clone. If the clone that saw the last number is gone, answer no and start above it, which takes its number from each entry whose document states none: tessr ledger reset adr --floor <a number above it> --plan. Only the owner of these numbers answers: an agent stops and asks its user. [y/N]
    ```

    Several read `the ledgers of adr, notes, which this clone saw up to ADR-7, given on 2026-12-20, and NOTE-3, given
    on 2026-11-02. Put them back as this clone saw them?`, and name `<registry>` in the reset. The day is the grant day
    of that number's row, left out where no row holds it. In Local mode one Ledger is the only one, so the question
    reads `this clone no longer holds`, and after `saw it?`, `If a later number was given, answer no and start above
    it, which takes its number from each entry whose document states none: tessr ledger reset adr --floor <a number
    above it> --plan.` The head put back is the newest that git still holds in the clone (*A Ledger head that git holds
    is on record too*, below) of those that descend from this clone's mark, else the mark: git's own fetch moves the
    view and no mark. In a clone with no mark of that Ledger, nothing tells whose it was: nothing is asked, and it is
    refused `E-ALLOC-ABSENT`. The newest is the one that gave the greatest number, and of two that gave the same, the
    one whose commit id sorts first. The number named is the last that the head put back gave. Where another head that
    the clone holds records a number which that one does not, nothing is asked (same bullet). A view on another history
    is not put back. Where git pruned the mark's commit, nothing is put back and nothing is asked: the refusal names
    `tessr ledger reset <key> --plan --floor <a number above the last one given>`.

    On `y`, each head is pushed as it stands, only where the ref is still absent, and judged by its read-back: the same
    commits and the same numbers, no reset. The run prints `put back ledger adr at <12 hex>` and goes on. On any other
    answer, or with no terminal, `E-ALLOC-REGRESSION` stands. The word has no typed form, so a script has no way in:
    `--new-ledger` starts a Ledger and puts none back. `tessr init` does not ask, and refuses as before.
    - **What each clone saw is read before anyone answers.** `tessr setup converge --plan` prints `would ask: ` and the
      question, then `would put back ledger adr at <12 hex>`, with no terminal and in a tree that drafts too. It writes
      nothing. Run in each clone, it names the number that each saw last, and the greatest is the one to put back.
      `tessr draft stop --plan` prints the same lines.
    - **When the clone that saw the most is gone**, the owner chooses a number above every one that was given, and
      starts there: `tessr ledger reset adr --floor 40 --plan`, then the apply it prints. The next mint gives `ADR-41`.
      The reset keeps each Entry whose document states its number, and releases the others, the rows of a table keyed by
      its text and the files with no number (RUL-53), which its plan lists. The Global registry keeps every name. A
      clone that saw more and comes back is refused, and its `next:`, the reset's plan, joins what it holds.
    - **What was given after this clone's head has no row**, so the plan cannot list it. A file whose name states such a
      number gets it back by its adoption. A document that states none is given a new one. The plan says so, and lists
      the only trace, each Citation on the Default branch of a number at or below the floor with no row. After the reset
      each is `E-CITE-UNKNOWN`, until that adoption or a correction by hand. The digest covers them.

      ```
      not listed: any entry given after ADR-7, the last number this reset knows; one whose document states no number loses it
      citations on the default branch of numbers with no row: 2
        docs/note.md:1:5	ADR-8
        docs/note.md:4:12	ADR-9
      ```
    - **A reset of a deleted Ledger needs that number.** Where the remote holds none, or this clone in Local mode, and
      no floor and no witness records its end, a reset with no `--floor` above every other witness writes nothing. It
      ends as a reset with nothing to do, with the `next:` of `E-ALLOC-REGRESSION`. Applied from a clone that was
      behind, it would release a row and bring back the old counter, with no question asked.
    - **After a purge or a clear** the push that undoes it stays printed (ADR-34.2.6): the floor or the witness holds
      every counter it deleted, and a grant counts from there (below).
  - **Where the clone sees that the numbers are taken, nobody is asked** (AC-460). The refusal gives the route to the
    Ledger, and only `--new-ledger` starts another. Two facts show it: another remote of the clone that holds the Ledger,
    and a **landed number**, read in the Default branch's first-parent history from the start in force (ADR-6.2):
    - **D** is the newest commit whose configuration declares the Registry's key while its first parent's does not; when
      every commit down to the start declares it, D is the start, or the root with none. A commit declares the key where
      its `.tessera/registries.toml` holds the table `[registries.<key>]`, whatever schema the file states and whether
      or not this build reads the rest: a schema bump declares nothing. A file that is no TOML says neither, and the
      walk passes it over;
    - a landed number is a number of the Registry that a commit after D adds to the Registry's storage, that D's tree
      does not state, and that lies above every counter a record keeps for the Registry's prefix: its floor and the
      counter the clear witness records (ADR-13.2), each read only where the start in force reads it. The number named is
      the greatest such number, with the commit that added it.

  The exact lines, for the fixture of AC-460 (Registry `adr`, declared at `3290ddd7cbf5`, `ADR-2` added at
  `60ae25dea762`, the remote `origin` a bare clone of the upstream), a mint refused:

  ```
  tessr: error[E-ALLOC-ABSENT]: refs/tessera/alloc/adr: origin holds no ledger of registry adr, though the default branch added ADR-2 at 60ae25dea762 after declaring the registry at 3290ddd7cbf5: a ledger granted it on another remote, as a fork's upstream holds its ledgers, and a new ledger would grant again every number granted there and never landed; if origin is no fork, tessr explain E-ALLOC-ABSENT gives the other ways out; expected the ledger that granted ADR-2, found no ref of registry adr on origin.
    next: git remote rename origin fork && git remote add origin <the URL of the repository you forked> && git fetch origin && git remote set-head origin --auto && tessr system fetch
  ```

  - **One action** (ADR-26.2.24.7): the command that brings what this clone lacks, the ledgers, before any other. `tessr
    explain E-ALLOC-ABSENT` names that route, then the other ways out, in this order: in a fork, `git push fork
    <branch>` and, without push rights on the upstream, `tessr draft start`; if other clones of this repository saw the
    Ledger, `tessr setup converge` at a terminal in the one that saw the greatest number, which puts it back; if that
    clone is gone, `tessr ledger reset <registry> --floor <a number above the last one given> --plan`; after a clear, or
    when no clone holds it any more, whoever owns the numbers starts one, at a terminal with `tessr setup converge`, or,
    where a landed number leaves nothing to ask, as `tessr setup converge --help` says.
  - **When another remote of the clone holds the Ledger**, read by one `git ls-remote <remote>
    refs/tessera/alloc/<key>` per other remote, in name order, the `next:` names the first that does and runs as
    printed, here for the remote `upstream` that `gh repo fork --clone` adds: `next: git remote rename origin fork &&
    git remote rename upstream origin && tessr system fetch`. A remote that does not answer is passed over.
  - **In Local mode**, for a landed number, the error reads `this clone holds no ledger of registry adr` and `found no ref
    of registry adr in this clone`, its `next:` is `work in the clone that holds this repository's ledgers`, and
    its message ends `; if no clone holds them, tessr explain E-ALLOC-ABSENT gives the other ways out`.
  - **A clone that lacks the history is refused for that first**: `E-RESOLVE-SHALLOW` stands in place of every
    `E-ALLOC-ABSENT`, before the other remotes are read and before anybody is asked, for `--new-ledger` too. The clone
    is shallow, or cut by a graft, above the start in force (ADR-6.2). A landed number may lie in what it lacks, and
    history a clone lacks is never read as empty (ADR-5.2). `tessr init` prints that refusal as its notice, and goes on.
    **What breaks if this is wrong:** on a throwaway repository, `TK-2` landed in a File registry after its
    declaration. A full clone refused to start the Ledger. A clone of depth 1 asked, and a `y` started it.
  - **A Ledger that could not start is refused for that first.** Its initialisation is computed from the Default
    branch alone, so what it would refuse, such as a number given to two documents (`E-HISTORY-NUMBER`,
    `E-HISTORY-REUSED`, ADR-5.2), is known before anybody is asked. That refusal stands in place of the
    `E-ALLOC-ABSENT` that asks for the word, in every command and its `--plan`: a word that leads to a refusal is not
    worth asking for. `E-RESOLVE-SHALLOW` and the refusal where the numbers are taken come before it, since they say
    that this history is not the one to read, or not here. `tessr init` prints it as its notice, and goes on.
  - **`tessr check` passes there, and says what it could not read.** A landed number means a lost Ledger, a fork, or a
    hand that wrote it while the Registry waits, and the last must stop no commit. So the initialisation judges the
    tree, whatever other Ledger the clone holds, and once per such Registry, where rule 1's notice goes: `tessr:
    notice[ledger]: adr: this clone holds no ledger of adr, though ADR-2 landed after its declaration: this answer reads
    the files alone, where a retired entry reads as bound`, then `  next: fetch the ledgers: tessr system fetch; if this
    notice stays: tessr explain E-ALLOC-ABSENT`, and in Local mode `  next: tessr explain E-ALLOC-ABSENT`. It speaks of
    the clone, never of the remote, which may hold a Ledger that this clone never fetched. `--json` holds
    `"missing"`, a list of `{"registry", "landed", "commit"}`. Where the initialisation does not decide the tree,
    `E-CHECK-LEDGER`, exit 2, takes `E-ALLOC-ABSENT`'s `next:` once the run's own fetch brought no ref of that Ledger.
    Before that fetch, in `tessr status` or offline, its `next:` is `tessr system fetch && tessr check`: a clone that
    only lacks a fetch is never told to rename its remote. The GitHub Action prints each `missing` entry as a warning
    (ADR-14.2).
  - **`--new-ledger` over a landed number** serves a hard fork that starts its own numbering, a first install whose
    numbers were written by hand after its configuration landed, and a Ledger lost with no clone left that holds it. Its
    plan and its run print, after the `created ledger` line, `tessr: notice[ledger]: adr: a new ledger, though ADR-2 was
    granted elsewhere: a number granted there and never landed may be granted again`. Under `policy.draft = "all"`, which
    refuses it in every tree, it runs between the two landings of ADR-34.2.11.4.
  - **`tessr mint --provisional` and `tessr draft start` are not refused**: they write no Ledger (above). A contributor
    without push rights drafts in a clone whose `allocator.remote` is the upstream.
  - **What it costs.** A first installation answers one question, whatever its registries, and a Registry declared later
    one more. Whoever writes in it before its owner, or with no terminal, meets one refusal. An agent that tries Tessera
    alone, in a folder of its own, is stopped until its user answers.
  - **What breaks if this is wrong.** Without the word, a contributor in a fork mints `ADR-3`, cites it, and learns at the
    pull request that the upstream gave `ADR-3` to someone else. With any commit after D read as a landed number, a
    first install whose configuration landed before other work would need the option in place of the question. So would a
    reinstall, if the counter of the clear's witness explained no number, as soon as a colleague lands one that the
    cleared Ledger granted (AC-461).
- **No number is given below one that landed above the counter** (AC-621). A Ledger rewound or replaced on
  the remote is whole in itself for a clone that never saw what it lost, and its next grant would give a lost number
  again. What such a clone does hold is the Default branch, so a number that stands there above the counter stops the
  grant.
  - **What stands there.** C is the Default branch's commit, as the run's own fetch brings it, or the local branch in
    Local mode. The numbers are those that C's tree states in the Registry's storage and, for a directory Registry,
    those that the history read of ADR-5.2 finds removed, down to the start in force, a number declared `reused` being
    read from its commit on. The branch checked out is not read, so one that is behind changes nothing.
  - **One fetch brings both.** Each fetch of a run that gives a number brings the Default branch beside the ledgers, by
    the refspecs of `tessr system fetch`, in the connection it already makes: a clone idle since before the loss would
    compare with a C that shows nothing. The run keeps the configuration it began with. A number is given before it
    lands, so each one Tessera gave and C holds is at or below the counter of a Ledger read with C. Before it refuses,
    the run fetches once more, so that no ref read a moment before another makes a refusal.
  - **Every grant compares again on its read-back**, before it prints anything, since a number may land between the
    fetch and the push. It is refused where C states a number it was just given, in another document than the one it was
    given to, or one above the counter read back. An adoption is compared as a mint is. A `map` line whose number C
    states in another document is no draft's, so the validation, run again once the Ledger is repaired, gives a new one.
  - **The number then goes to the document that landed.** Its grant stays in the Ledger, held by the adopted file, or by
    no file after a mint. The second action of the refusal is `if it is a record written by hand, give it its number:
    git merge --ff-only origin/main && tessr relink ADR-5 docs/adr/005-by-hand.md --now`. Beside an unbound or pending
    Entry (ADR-5.2), `tessr relink --now` accepts one that this tree binds, where C's tree states its number in the
    document at the path given and not in the one at the place the Ledger records. So it does for an adopted file that C
    holds too, an older one or one listed in `citations.debt`. The file that loses the number is an Unregistered file
    again, and `tessr adopt` gives it the next one. A tree that drafts refuses it `E-DRAFT-SHARED`, as every act with
    `--now`. No line of the Moves file can state it, so the `next:` there is the validation, `tessr draft stop --plan`,
    after which it runs.
  - **What `tessr check` prints at the landed file depends on what the clone holds:**
    - **The Entry is bound here to a file that C lacks.** The `next:` is that `tessr relink … --now` alone: what landed
      holds the number.
    - **The Entry is bound here to a file that C holds.** Both landed, and the number may be either's: an older file
      that this refusal numbered, or an Entry whose number someone wrote in another file. The `next:` is a choice, `if
      ADR-5 is this file: tessr relink ADR-5 docs/adr/005-by-hand.md --now; if ADR-5 is docs/adr/loose.md: take ADR-5
      out of this file's name and first line, then adopt it: tessr adopt <its path> --plan`.
    - **The Entry is pending here**, after a refused mint or in a clone that lacks the adopted file. The `next:` is the
      choice of ADR-26.2.24.7 for a candidate that states a pending Entry's id.
  - **What is refused.** Every act that would give a number of the Registry at or below the greatest of them and above
    the counter: a final mint, an adoption, the commit hook's included, a validation, and the `--plan` of each. The
    plan of an adoption is refused in Local mode alone: with a remote it fetches nothing (ADR-5.2), and nothing tells
    whether the clone's view and its Default branch came by one fetch. The refusal is
    `E-ALLOC-LANDED`, exit 1, nothing given, and acts in other registries go on. One act passes: the adoption of the
    greatest itself, in the file or the row in which C states it. It adopts that one first, whatever the order of the
    Moves file, and the numbers it gives by the counter follow. A mint of that very number is refused, and so is its
    adoption in another file: a Ledger rewound by one grant gives it next. A draft gives no number, so it is not
    refused.

    ```
    tessr: error[E-ALLOC-LANDED]: refs/tessera/alloc/adr: ADR-7 landed on origin/main at 60ae25dea762, above the ledger's counter 4: it was written by hand, or the ledger lost its grant and ADR-5 may be given already; expected no number of adr on origin/main above 4, found ADR-7.
      next: if tessr gave ADR-7, if it is a mistake or if you do not know: tessr explain E-ALLOC-LANDED; if it is a record written by hand, claim it: git merge --ff-only origin/main && tessr adopt docs/adr --plan
    ```

  - **Two causes, one act each.** Nothing in the clone tells a number written by hand from a lost grant, so the `next:`
    puts the condition first. The claim is ADR-26.2.21's. Where the greatest number's file is gone, there is nothing to
    adopt, and the second clause reads `if it was written by hand, land it as reused: [registries.adr.reused] 7 = "<the
    commit that removed it>" in .tessera/registries.toml`. The line gives 7 to nobody, so the clause is to read `if it
    was written by hand and is gone for good, land the line that keeps 7 from every document: …`, then `; if you want it
    back: git restore --source=<that commit>^ -- <its path> && tessr adopt <its path> --plan` (AC-draft-38e81b-2; decided, not
    built). `tessr explain E-ALLOC-LANDED` says how to know: whoever landed the number runs `tessr system fetch` in the
    clone that did it. Refused `E-ALLOC-REGRESSION` there, the Ledger lost grants, and that refusal's `next:` repairs
    it. It also says that a draft waits for neither.
  - **A mistake is not claimed**, since a claim is for good: a `9000-…md`, or a bare year, `2024-roadmap.md`. The same
    `tessr explain` names the ways out. The file is listed in `registries.<key>.storage.exclude`, which one landing
    settles whether the file stays or goes: a file that it covers stops no grant. Its number is given to nobody, and a
    mint passes over it. Or it is deleted, then its number declared `reused`, two landings; a mint passes over that
    number (below). An Entry's own file, renamed to state another number, is renamed back: `tessr check` names it,
    `E-ENTRY-NAME`. In a Registry kept in one file, the row is corrected or removed. A date lead states no number
    (ADR-4.2), nor does a row of the Global registry, so neither refuses anybody. A file that `citations.debt` lists is
    a candidate like any other.
  - **Who is refused though nothing was lost.** Everyone who asks for a number after a hand-written one landed above the
    counter, past the gate that refuses it (`E-ENTRY-UNREGISTERED`), until one person claims it or takes it out. A
    number adopted by hand moved the counter. A gap, and a number that a floor or a clear's witness covers, are below
    it. 
  - **What it costs.** No round trip: one more ref in a fetch the run makes, and the Default branch's new commits, which
    the clone's next `git fetch` would bring. `tessr status` already reads the numbers of C's tree for its view notice.
    The history read is one path-limited `git log`, kept in the derived index by C, so a mint pays it once per commit
    that lands.
  - **What breaks if this is wrong.** On a throwaway repository, its Ledger rewound past `ADR-3`, landed in
    `003-two.md`, a mint in a fresh clone gave `ADR-3` to `003-another.md` with exit 0, and so did one in a clone idle
    since before.
- **A number that a document bears is given to no other** (AC-draft-38e81b-2; decided, not built). A document bears the number that
  its Registry's declaration reads in its name (ADR-4.2). That number is given only to a document that bears it, and a
  document that bears one is given no other.
  - **A grant passes over it.** A mint, an adoption of a file that states no number, the commit hook's adoption, a
    validation, and the `--plan` of each, take the next number that no document of C bears or holds in its name, in the
    Registry's storage, C being the Default branch's commit above. So a number that the declaration does not read is
    passed over too, and so is that of a `.mdx`, `.markdown`, `.rst`, `.adoc`, `.txt` or `.mediawiki` file, or of an
    excluded one. An image's is not. Where the declaration reads the number of an excluded file, that number stays taken
    once the file is gone (RUL-158.1), as any removed number does: `exclude` decides what is a candidate, never what was
    held. The counter never moves to such a number, nothing is refused, and the act says once which numbers it stepped
    over and why. A name read wrongly here costs one number that nobody gets.
  - **A number that the declaration reads, landed above the counter, still refuses the act** (`E-ALLOC-LANDED`). An act
    that steps over a number is judged by the one it would have had without that step.
  - **The read-back compares these numbers too.** Where a file landed between the fetch and the push, and its name holds
    a number just given to another document, the act is refused as for a number that landed. A file that lands after the
    act has reported comes second, and its adoption is refused.
  - **A removed number is never given again, not by an adoption either** (RUL-draft-38e81b-6, AC-draft-38e81b-2; decided, not
    built). One document has it, for ever, above the counter or below. An act that claims it for another file is
    refused `E-ADOPT-NUMBER-TAKEN`, even where the same act claims the greatest number that landed.
    - **The same document** is told by what is recorded for the number, its texts and its titles, as ADR-5.2 defines
      them (*A place keeps its Entry's document*). No other definition exists, and a place alone proves nothing. An
      Entry whose file is gone is that file again when it is back at its place with the text or the title. Any other
      file there binds nothing, and a person says otherwise with `tessr relink`. A removed number returns with the text
      alone, unchanged: its document had ended.
    - **The Ledger holds what was removed.** A number that a document of C's history bore after the Ledger began, which
      no file of C bears and no row holds, is the first such document's. Each commit of the Ledger, and `tessr setup
      converge`, records it as removed, with its text and the commit that removed it, up to the counter. Above the
      counter it stops the grant (AC-621), unless a `reused` line names it or `exclude` covers its file: a mint then
      passes over it.
    - **Neither the Horizon nor a clone's depth frees it.** The rows are read whatever the Horizon. A move of the
      Horizon past a removal that no row and no `reused` line holds is refused. `tessr setup converge` records the
      removal up to the counter, and above it a `reused` line holds it (ADR-6.2). That line stays for as long as no row
      holds the number: taken out after such a move, it leaves nothing that shows the number. A clone cut above the
      start in force does not hold what may have been removed. There each act that would give a number, or claim one
      with no row, is refused `E-RESOLVE-SHALLOW`, with the fetch that brings the history. That costs such a clone its
      mint, though the hook already refuses the commit there (`E-CHECK-SHALLOW`). A draft needs none of it. The numbers
      of a Ledger that was purged stay as RUL-158.4 has them.
    - **A document brought back with an edit** is another text. The refusal gives the way: bring it back as it was,
      adopt it, then edit it. No declaration is needed.
    - **What an honest user loses.** A successor can no longer be written under the number of a removed document. It
      takes the next number.
    - **After the first Ledger, `reused` gives a number to nobody** (RUL-199.1). A line of it says that a number above
      the counter was written by hand and is gone, so that a mint passes over it.
    - **A Temporary registry is unchanged**: a removal is final there, and a task that comes back is a new one
      (ADR-16.2).
  - **One pure function gives numbers.** `decide` takes the act, what each name states, the Ledger's rows and counter,
    the numbers that the history shows removed, whether the clone holds that history, and, for each removed or unbound
    number, its place and which file has its recorded text or title. It returns what is given, returned, refused, left
    aside and passed over, and it reads neither git nor the disk. It alone can make a `Grant`. The two functions that
    write a row in a Ledger, `build_child` and `build_initial`, refuse a new row, and a removed row that becomes active,
    that no `Grant` names. So an act that goes round the rule has nothing to write. `build_child` keeps every row of the
    head it is given, so no caller can drop one.
  - **What is checked, and how far.** Three files, three numbers, every act, every state of a row and every recorded
    text or title are enumerated. The model `models/borne-numbers/BorneNumbers.tla` adds time: files that land, are
    renamed or are removed by hand between any two steps, and a Horizon that moves. Both leave out the numbers that
    another head of the Ledger records, one more set of taken numbers. The model also leaves out a cut clone, the
    numbers that `reused` names, a held Entry's own file, `retire`, `relink`, `restore`, a reset and a purge, as its
    heading says. Assumed: that git lists C's names as they are, and that the push honours its lease.
  - **What it costs.** The numbers that C's names hold are read with the landed ones, in one listing, and kept by tree,
    so a second mint reads nothing again. A folder whose files all follow the declared naming prints nothing more.
  - **What breaks if this is wrong.** In a folder with `0001-a.md`, `0002-b.md`, `0003-c.md` and `ADR-004-queue.md`, a
    mint gave `ADR-4` to a new document. A line that cited the queue then meant that document, and `tessr check` was
    green.
- **A grant counts from the greatest counter on record** (AC-621): the Ledger's own, the floor of its prefix
  and the one the clear's witness records for it, each read where the start in force reads it (ADR-13.2). A purge or a
  clear made by mistake is undone by a push of the head it deleted, and a reset can join one, so a Ledger may stand
  below either. A mint, an adoption of a file that states no number and a validation then take the number after the
  greatest. The numbers between are passed over: nothing is refused, and nobody has a Ledger to repair. The counter also
  passes over each number that `registries.<key>.reused` names (ADR-5.2), since a document had it already.
  - **A Ledger head that git holds is on record too** (AC-636), though no command read it and the remote
    holds it no more. Two fetches of git's can follow each other with no command between them, and the second replaces
    or prunes what the first brought. Each number that such a head records and the Ledger does not is passed over, as
    one that `reused` names is, and the counter stays the Ledger's own. The High-water mark plays no part: a retirement
    or a read can move it past that head, and the head still counts.
    - **Those numbers alone, never the counter.** Either the Ledger lost that head, or its owner took a wrong one back,
      and a forced push leaves nothing that tells which. With the head's numbers alone passed over, both cost what
      they must: `DEC-4`, lost, is not given twice, and `DEC-9000`, adopted by mistake and taken back, takes one
      number, when the Ledger reaches it. After it, the next number is still `DEC-4`.
    - **Passed over, never refused.** A colleague whose git fetched a wrong head, and fetched again once its owner had
      taken it back, goes on, and needs no repair and no right to push. A clone whose command read the head has it as
      its mark, and is refused as before. So is one whose git has not fetched since: its next command moves the mark to
      the view before it fetches (rule 2). The run that steps over a number says so once, on the error stream:
      `notice[ledger]: adr: DEC-4 is passed over: <12 hex>, a ledger head this clone holds, records it, and origin's
      ledger does not`. It names each run of numbers that it steps over, `DEC-4 to DEC-6 are passed over: <12 hex>, a
      ledger head this clone holds, records them, and origin's ledger does not`, and none that it does not reach. Its
      `next:` is `if the ledger lost it, its owner joins it: tessr ledger reset adr --include <sha> --plan; if it was
      taken back on purpose, nothing is left to do`, and for a run of numbers `lost them`, `joins them` and `if they
      were`. **It names the greater numbers that the head records too**, since `--include` joins them all: `records it
      and DEC-9000, and origin's ledger does not`. Numbers that follow each other are one run, and a comma parts the
      runs: `records it and DEC-9000 to DEC-9001, DEC-9003, and origin's ledger does not`. Its `next:` is then `if the
      ledger lost them all, its owner joins them: tessr ledger reset adr --include <sha> --plan; if some were taken
      back on purpose, its owner joins the last commit before those, which this lists: git log --oneline <sha>; if all
      were, nothing is left to do`. The subject of a Ledger's commit tells a mint by its number, and an adoption by its
      count of files. `--json` holds `"passed_over"`, one `{"registry", "remote", "first", "last", "head"}` for each
      notice: `first` and `last` are ids, and `head` is the whole commit id. Where the head records greater numbers,
      `"beyond"` lists their runs, each `{"first", "last"}`. The command line writes the notice from it.
    - **A draft that such a head granted keeps its number** (AC-625): its line in that head's `map` is obeyed, below the
      Ledger's counter too. Where the Ledger gave that number to another document since, or a floor covers it, the draft
      takes a new one.
    - **A number that a document states** is refused where such a head gave it to another document:
      `E-ADOPT-NUMBER-TAKEN`. The document that had it is adopted under it. Which one that is, that head's record says,
      as ADR-5.2 defines it: the file with a text recorded there, or the one at its place with a title recorded there.
      Today the same path is enough (AC-draft-38e81b-2; decided, not built). A clone that does not hold that head adopts the other
      one.
    - **A lost Ledger is not put back below such a head.** Where no one head that the clone holds records every number,
      nothing is asked, since another clone would give again what the head put back does not record. The command is
      refused `E-ALLOC-REGRESSION`: `the ledger is gone, and no one head of it that this clone holds records every
      number given`. It then names every such head and its numbers, and its `next:` is the question of a reset (next
      item), with `--floor <a number above the last one given>` before `--plan`.
    - **A reset asks which.** While such a head is neither joined nor an ancestor of one that is, the plan is refused
      `E-RESET-HISTORY`, naming every one, `DEC-4 in <sha>`, less those that another one descends from. `--include
      <sha>` joins one, and nothing else does, whether the remote holds a Ledger or none. `--unknown released` leaves
      out each that no `--include` names. The `next:` is `if the ledger lost them: tessr ledger reset adr --include
      <sha> --plan; if they were taken back on purpose: tessr ledger reset adr --unknown released --plan`, with one
      `--include` for each head and the options typed. Where there are several, the message ends `; where some were
      lost and others taken back, type --include for each lost one, and --unknown released`: a question about one head
      alone would leave the others out in silence. Joined unasked, a head taken back would set the floor above
      `DEC-9000` for good. Left out unasked, a lost number would be free again.
    - **Where the heads are read.** In git's log of the view `refs/tessera/fetched/<remote>/<key>`, read as ADR-29.2.5
      says, and else among the clone's objects, reachable or not. From the objects, only what another clone wrote is
      taken: a commit of this one may have lost its push. From both, a head counts that descends from the view's head or
      from the mark, or shares a grant with one of them. Where a shallow fetch cut the history between the two, a row of
      the same number, place and file in both is a shared grant. The commit that starts a Ledger is no grant: two
      Ledgers that number apart, as a fork's and its upstream's, can start with the same one. A head whose end a purge
      or a clear recorded does not count: it is judged by its counter, as a stale mark is (ADR-13.2).
    - **In a partial clone, a head that cannot be read counts for nothing**, and nobody is refused: this is a safety,
      never a lock. The clone holds every commit but not every file, and the remote may no longer give a file of a head
      that it lost. Which heads descend from the view or the mark is therefore judged on commits alone, before any file
      is read. The files of a head that git's log names are asked of the remote once: in one fetch for all, and, where
      the remote refuses it, in one for each head, since one lost file fails the whole fetch. The search of the objects
      fetches nothing, and takes the heads whose files the clone holds. A head is saved as unread only where the remote
      says that it lacks a file of it, and is then not asked for again. A fetch that broke says nothing of the kind,
      even where the remote answers another request just after: nothing is saved, and the next run asks again. No
      notice names a head that was not read: after a purge it would be a false alarm, and the clone cannot name the
      numbers.
    - **None counts while a line of Tessera's stands under another remote**, or names another remote's view, as in rule
      2: the view may then hold what that remote served. In Local mode, git's own fetch writes no Ledger, and nothing is
      looked for. A copy, next, counts in both.
    - **A copy counts by its ref** (ADR-1.2, AC-644). In each run that looks, the head of every ref under
      `refs/tessera/alloc/` that is a copy naming this Registry's key counts as a held head: the clone's view of the
      remote's refs, or in Local mode its own. It counts whatever git's log says, whoever wrote it, and whether or not
      it shares a grant with the Ledger, since it may be all that is left of a lost history. So a mint passes over its
      numbers, and by the rules above an adoption is refused a number that it gave to another document, a question to
      put a Ledger back counts it, and a reset asks. Read from the ref, it adds nothing to `held.json`, where a search
      still writes each head it finds, a copy's commit or not, so that no copy weakens the rules above. Deleted, it
      counts no more, unless a search finds its commit among the clone's objects, as it finds any head. In a partial
      clone, its files are fetched as those of any ref are (ADR-29.2.5), so it is never left out as unread. In Local
      mode, the notice says `this clone's ledger` for `origin's ledger`, and its `"remote"` is null.
      - **What it does not cover.** A mint that pushes first has not read a copy pushed since its clone's last fetch, so
        it can give a number that this copy records. That takes a Ledger set back by hand, with its only full copy
        beside it. A read before each push would cost every mint a round trip.
      - **What breaks if this is wrong.** A Ledger is set back to `DEC-3`, its copy at `DEC-4` stands under `dec-bak`,
        and every clone that fetches it gives `DEC-4` again.
    - **A log that exists proves nothing about what came before it.** git deletes it with a ref it prunes, and starts it
      when it is asked, or by a setting of the user's. By default, it can drop an entry once it is 30 days old. So the
      log is read alone only where it holds the entry that Tessera wrote in it before its last search of the objects,
      and for 30 days after that search, whatever git keeps longer: until then, git has dropped no head that came later.
      The run that searches writes that entry first: it moves the view to its head's parent and back, by two
      compare-and-swap updates with `--create-reflog`, and a read between them answers from the mark (rule 1). It then
      searches, and saves in `$GIT_DIR/tessera/held.json` that entry's name, the date, and each head found with the
      numbers that the Ledger does not record. From then on git adds to the log at every update, the user's own fetches
      included, and no setting changes. Where the entry, the log or the file is gone, the next run searches again, and
      what the file says still counts.
    - **Which runs look.** One that gives a number, in the Ledger it gives it in, as it counts: `tessr mint`, `tessr
      adopt`, and `tessr sync` or `tessr draft stop` that grants a draft. One that asks whether to put a Ledger back.
      And a reset. A plan of theirs looks, and writes no entry and no file. The engine keeps what its search found for
      the commands of the same environment that follow (ADR-3.2.2), as long as the clone gains no object. No other
      command does: `check`, `status`, `system fetch`, a `sync` that grants nothing, `retire --now` and `restore --now`
      cost what they cost.
    - **What it costs.** One search at most for a command, whatever the number of its Ledgers. It writes the entry of
      every Ledger of the remote that the clone holds, searches once, and saves what it found for each. Without a
      search, one git process for each Ledger granted in, which reads the log, and for a validation one more, which
      finds the heads that the Ledger does not descend from. What a commit says never changes, so an engine reads each
      commit that the log names once in its life, for every environment (ADR-3.2.2), and a long log slows no series of
      grants. The search lists every object of the clone, so it grows with the repository: 12 s for 1.2 million objects.
      Nothing is printed meanwhile, and no interim answer is sent (UGD-21.4.1). The fetches of the held heads' files, in
      a partial clone, are as silent. A run that they and the search make longer than the client's bound, 90 s, ends
      `E-ENGINE-LOST` though the number is given, and its `next:` reads what was given. The search is made at the first
      grant after an upgrade, after a prune of the view of the Ledger granted in, and 30 days after the last one. A
      Ledger with no grant yet has a head with no parent, so no entry is written there, and its second grant searches
      again.
    - **A number that landed above the Ledger's own counter is refused as below** (`E-ALLOC-LANDED`), and never passed
      over in silence: an act that steps over a number is judged by the one it would have had without it.
    - **A gap for nothing.** A clone that lost its clone id, as `tessr setup clear` removes it, takes its own refused
      mints for another clone's. So does the copy of a whole clone that ADR-3.2.2 offers, which draws a clone id of its
      own. A `git clone` of a local path copies the unlanded grants of the repository it is made from, with those its
      Ledger lost. Each passes over a number that nobody has, or asks at a reset about it.
    - **Names are not covered.** The Global registry's numbers are passed over as any other's. A name that only such a
      head bound is free, and can be bound again to another Entry.
    - **Rejected.** *Every number up to the head's counter passed over*: one wrong `9000-x.md` takes thousands of
      numbers from the whole team, through one colleague's fetch. *A question above some distance*: no distance is
      right for every Registry, and it stops people for a decision that the owner has made. *A head that its owner
      replaced no longer counts*: a forced push does not say so. *The mark moved to that head*, and the command
      refused: the mark can move past the head first, and a colleague who ran nothing is stopped.
    - **What breaks if this is wrong.** A colleague is given `DEC-4`, and `git fetch` brings it. The remote's Ledger is
      set back to `DEC-3`, and `git fetch` brings that. The next mint gives `DEC-4` again, exit 0. Where the Ledger was
      deleted, the owner's own `y` puts back `DEC-3`, on a question which says that this clone saw no more.
  - **The remote's record counts, not the clone's view of it.** A mint that pushes first has fetched none, and a purge
    can be made and undone after any act's fetch. So every act that grants compares again on its read-back, which
    brings the floors and the witness, before it prints anything. A number that the counter gave at or below one of
    them is told to nobody. The act goes on from the head read back: its next commit releases that number, unbinds the
    names it bound (`unbind-name`, ADR-34.2.4), which leaves the file, the row, the name or the draft free, and gives
    the next one above. A number that a file or a row states is compared with the floor alone, since the witness
    refuses no adoption (ADR-13.2): at or below it, one commit releases it and grants nothing, and the act is refused
    `E-ADOPT-FLOOR`. The document that had the number first cannot take it back: adopted, it gets a new one, once its
    name and first line state none.
    - **Until that release lands, a `map` line of such a number is not obeyed**, and the number is released on proof,
      one case apart. The proof is that no head which the floor or the witness lists as deleted holds the commit that gave it.
      One case has no proof: a purge may take its counter from a clone's mark, above every head that the floor or the
      witness lists. Nothing then tells whose a number between the two was, and it is read as taken: an honest number
      may be taken back, and none is given twice. The validation then gives the draft a new number, and releases the
      old one in the same commit. It brings by its id a deleted head that the clone lacks. Where the remote no longer
      gives it, nothing is released and nothing granted: `E-RESOLVE-SHALLOW`, `DOC-draft-3f9a1c-1 was given DOC-5, a
      number that a purge or a clear recorded, and only the ledger it deleted tells whether another document had
      DOC-5; nothing is granted`, its `next:` `validate this branch in a clone that holds <12 hex of that head>: tessr
      draft stop --plan`. A number that the Default branch states in that draft's document is kept.
    - **Of a commit that gave several numbers, only those that a record holds are released.** The others stand, so the
      titles of one `tessr mint --also` may hold numbers that are neither consecutive nor in the order typed: with a
      floor at 6, three titles given 5, 6 and 7 end at 8, 9 and 7. To release 7 too would burn a number that nobody
      else had.
  - **What it costs.** One comparison, and one more on the read-back: each fetch already brings the floors and the
    witness. Where the read-back finds such a number, one push more.
  - **What breaks if this is wrong.** On a throwaway repository, each line followed being one `tessr` printed, a purge
    undone left the Ledger at counter 1 beside a floor at 2, and the next mint gave `DEC-2` a second time.
- **A place holds one Entry** (AC-626). A place is a file's path, or a row's key in its file. Each new row's
  place is compared with those of the Ledger commit it is built on, and with the other rows the same commit adds, at
  every attempt, under full case folding and NFC (ADR-4.2). Where the Ledger holds it, the act is refused, its `--plan`
  too, and gives nothing in that Registry: a mint `E-MINT-EXISTS`, an adoption `E-ADOPT-KNOWN`, and a validation
  `E-DRAFT-CONFLICT`, a row keyed by its text being drafted as an adoption is (ADR-34.2.9). The plan of an adoption
  fetches nothing (ADR-5.2): it judges the Ledger that its `computed against ledger` line names, the one last fetched, so
  its act may still be refused. Two equal places that one adoption or one validation would add are refused
  `E-ADOPT-DUPLICATE` for rows and `E-ADOPT-CASE` for files. A mint had compared with its own tree alone, which does not
  show what another clone holds:

  ```
  tessr: error[E-MINT-EXISTS]: docs/wip.md#fix-login: WIP-1 holds this place in the ledger, on this branch or another; expected a place no entry of wip holds, found WIP-1.
    next: take another title
  ```

  - **The tree is compared under the same folding, by a validation too**: a tracked file that a final path equals but
    for case is another file there, as it is for a mint.
  - **A retired Entry keeps its place**, and so does one whose branch was abandoned: a Citation of it still names that
    document. A released row leaves its place free. A row of the Global registry is held by its names
    instead (`E-NAME-TAKEN`, ADR-23.2.2).
  - **So does one removed from a Temporary registry.** A removal is read from the history of its place, and is final
    (ADR-16.2). A second Entry at that place is removed by the same commit: its number is dead the day it lands. A task
    that comes back takes another title.
  - **The way on is named.** For a drafted row the `next:` of `E-DRAFT-CONFLICT` is `to give this row a number of its
    own, change its title, edit line 2 of .tessera/moves to its new key, then grant it: tessr sync; if WIP-1 is this
    very row, delete that line`.
  - **What it costs.** One lookup in a set the mint has already read, and no git process.
  - **What breaks if this is wrong.** Two clones mint `fix login` and `fix, login` in a table keyed by its text. Both
    get the key `fix-login`, one as `WIP-1`, the other as `WIP-2`. Once both land, one row answers to two ids, and
    `tessr check` finds nothing.
- **The first grant of a prefix whose tree shows another numbering of it is refused** (decided and built on 2026-11-29,
  AC-464; from the second quickstart run, where a repository holding 17 decision records `adr-001-…md` at its root, cited
  as `ADR-005`, got `ADR-1 "Use PostgreSQL"` beside its own `ADR-001 "Use ADRs"`, for good). The grant is the act no
  command undoes, and a notice an agent reads past makes that failure permanent, so it is a refusal. `tessr mint` of a
  directory Registry whose Ledger holds no row, `--plan` included, reads the working tree, as its own configuration
  classifies it, for **the evidence**: the numbered files of a folder of documents or of the repository root, two or
  more, whose names state the prefix (`adr-001-use-adrs.md` states `ADR`, ADR-26.2.21), outside the Registry's storage
  or in it under a name its template does not number; and the zero-padded ids of the prefix that the citation scope
  reads padded to another width than the Registry's file names, as `E-CITE-WIDTH` reads them (`ADR-005` where the
  names pad none, ADR-7.2): one padded as the names are is `E-CITE-PADDED`, of the same numbering. A file `citations.exclude` or `citations.history` matches is no evidence: classifying it
  is the escape for another numbering kept apart, and needs no flag. With evidence the mint is refused
  `E-MINT-NUMBERING`, exit 1, before any write: `<PREFIX> has no grant yet, and the working tree holds another
  numbering of it: a first grant would start a second numbering beside it, for good`, found `<n> numbered files
  (<first> …); <m> padded ids in <k> files (<id> in <file>)`.
  - **Its `next:` numbers the records in the Registry**, each under the number its name states: `number those records
    in <key>, each under the number its name states: ` then the files moved into the storage, `mkdir -p <storage> &&
    git mv <file>… <storage>/` (`mv` for a file the index does not hold), or, when every file is in one other folder,
    `tessr registry move <key> --path <folder>`; then `tessr setup detect <key>`, which writes the template their names
    state, carries their debt and drops what it leaves with no finding (ADR-8.2); then the landing and `tessr setup
    converge`, whose first run after it adopts them as the projection of a Ledger that has granted no number (ADR-8.2).
    With padded ids alone, whose records the tree does not hold, it reads `if they cite another numbering kept
    elsewhere, add the files that cite them to citations.history in .tessera/registries.toml (<file>…), then mint
    again: <the mint as typed>`.
  - **`init` states it** before any grant: for each Registry its draft declares with evidence and no file its
    template numbers, whose Ledger's creation therefore adopts nothing, a line `another
    numbering of <PREFIX>: <what shows it>; tessr mint <key> refuses its first grant until they are numbered in it, or
    listed in citations.history or citations.exclude`, in `--plan` and in the draft, and the draft's `next:` ends `;
    then, before its first mint, number the other <PREFIX> records in <key> as its refusal names: tessr mint <key>
    "<title>" --plan`. An adoption is no second numbering: it takes the number a name states.
  - **What breaks if this is wrong.** A repository whose old notes hold stale padded ids meets one refusal at its first
    mint, and one classification lifts it; a refusal missing gives one prefix two numberings, the failure this rule
    exists for.
  - **Under a cite policy and a shared folder** (RUL-182). A padded id of a Registry whose cite
    policy is `relaxed`, the default, cites that Registry's Entry (ADR-7.2) and is no evidence: the numbered files
    are, and under `strict` the padded ids at another width too, as above. The `next:` adopts the records where they
    stand: when every numbered file stands in one folder, the repository root included, it is `tessr registry move
    <key> --path <folder>`, which writes `candidates = "named"` for the root (ADR-5.2), then `tessr setup detect
    <key>`, which writes the template and, for a shared folder, `candidates = "named"`, then the landing and `tessr
    setup converge`, which adopts them by the projection of ADR-8.2. The `git mv` into the storage stays the fallback,
    for numbered files spread over several folders. The `next:` for padded ids alone stays, for a `strict` Registry.
    **What breaks if this is wrong:** counting the padded ids of a `relaxed` Registry refuses a first grant for
    citations that the adoption will resolve; under `relaxed`, another numbering shown only by its citations, its
    records kept outside the tree, gets no refusal, and its old ids cite the new grants, the price ADR-7.2 names.
- **Confirmed while building** (RUL-20): `.tessera/` is committed between `init` and the first
  mint; publishing fast-forwards a remote holding an earlier version of the same history; a new
  Ledger's counter starts at the larger of `counter_start − 1` and the highest adopted number.

## 3. Why

- A ref outside every branch is shared by all of them, and git's own non-fast-forward rule plus
  the receive side's compare-and-swap give exactly one winner per race, with no service to run.
  Measured on GitHub: custom refs are accepted, listed and served by an explicit refspec, and 50 of
  50 two-way races had exactly one winner.
- The read-back makes the protocol independent of how a host reports a push: an identical-object
  push exits 0 as "up to date", and the per-mint nonce makes two minters' objects differ.
- Hosts cannot protect a custom ref (GitHub rulesets refuse the pattern; a plain git remote
  accepted a forced push even with `receive.denyNonFastForwards`), so the high-water mark is the
  clients' own protection, and it is load-bearing.
- A plain push is a compare-and-swap only against a remote that moved forward: it lands on a ref that was forced
  back or deleted. A push that names its expected commit lets the remote's ref move from one value alone, which is
  what a chain of grants needs, and what `git update-ref` always gave Local mode.
- The fetch before a mint's push buys likelihood, never safety, and is a fifth of a mint against a hosted remote.
  Who wrote a Ledger's last two commits is read from the Ledger, so the rule that spares the fetch needs no clock, no
  record of its own and no setting, and it can only cost a push: two clones that share a clone id, or a head that
  moved, are refused by the remote.
- Group commit and the winner's wait came from measurement: two clones minting back to back lost
  about 0.6 % of mints to contention before; with the wait on the loser, a loser kept building on
  heads the winner had already replaced. After: 1 600 mints from 16 clients in 200 Ledger commits
  and 16–19 s instead of 212 s, and two clones split their wins evenly.
- A draft is read from the working tree, and its final number from the Ledger, because the clone that minted
  it is not the only place it lives: a draft is committed on a branch, checked out elsewhere, and synced from
  any clone. The pair on the Ledger is what lets a Citation of the draft, in any tree, be told its final id: it
  is a grant, and grants are the Ledger's.
- A draft is committed and reviewed before its number is spent, as a Rust RFC's `0000-` placeholder or a
  towncrier orphan fragment is; refusing it at the first commit made drafting a single sitting on one machine,
  and left a contributor without push rights on `refs/tessera/*` no clean pull request. The gate moves to where
  the draft would land.
- A grant's order is a statement about the change, as a move is, so it is written in the tree, where the
  change's reviewer reads it and whoever syncs the branch applies it. An order never rots: a number written in
  the tree would be false as soon as another clone minted. Sync prints each grant it makes, so the author
  reads the exact numbers once they are given.
- A draft mint that wrote the shared Ledgers would spend the very thing drafting defers: a user who drafts
  before declaring the right registries would find every Registry of the first configuration created, its
  prefix recorded for ever.

## 4. Consequences

- **A mint that fetches first costs a fetch, a push and a fetch**, the last being the read-back: 3.3 s at the median
  against GitHub, and 0.15 s against a bare repository on local disk (2026-12-02, git 2.43.0 over HTTPS, a
  round trip of 24 ms, 40 mints in series by one clone). The three operations are 96 % of the hosted figure. A mint that
  pushes first (section 2) costs the push and the read-back. Bursts are amortised by group commit.
- **Mint titles are permanent remote data**: a Ledger commit stays fetchable by its SHA after its
  ref moves, until the host's own cleanup runs. A title must never carry a secret.
- **Where a number can still be granted twice.** No Ledger starts in silence (section 2). In most cases left, a person
  moved or copied what git holds, or gave a wrong word, and nothing within a clone's reach shows the fault:
  - **A Ledger rewound or replaced on the remote, whose lost numbers left nothing on the Default branch**, in a clone
    that never saw them: never landed, landed as a name of the Global registry, or as a row since removed. The remote is
    the one record of what it granted, and a file that states no number, or is gone with no history read (ADR-5.2),
    shows none. Nor does a shallow clone show a file removed before its boundary (it will give no number: AC-draft-38e81b-2;
    decided, not built), nor a moved Registry one removed from its former folder. A clone that saw a lost grant refuses,
    and a number that landed stops the grant (section 2). A copy of the whole remote put back from an older day takes
    the Default branch back too, and then a number that had landed shows nowhere either.
  - **A rewound Ledger put back by the printed push, from a clone that was behind.** The push puts back the newest head
    that clone saw, and asks nothing: a fresh clone already grants on the rewound Ledger. What a third clone saw above
    that head is given again, unless it landed.
  - **A clone whose command read a head that the owner took back.** It is refused, as one that saw a lost head is,
    until a person takes a fresh clone: the owner's own clone too. Any command that reads the view is enough, `tessr
    status` for one. So does a command run after git fetched that head and before it fetched again. What git brought
    and then replaced, with no command between, stops nobody (section 2, *A Ledger head that git holds is on record
    too*).
  - **A Ledger head that git alone fetched, and has since thrown away** (section 2, *A Ledger head that git holds is on
    record too*). Nothing in the clone shows it, so what it gave is given again, unless it landed. git expires the
    entries of a log that lead nowhere after 30 days, and prunes an unreachable object after two weeks, or at once when
    a person asks for it. A shorter `gc.reflogExpireUnreachable`, set by the user, hides a head sooner. A number that a
    run has already found stays on record in that clone alone: a lost Ledger is then put back without it, and another
    clone gives it again.
  - **A Ledger head whose files a partial clone lacks**, and that the remote no longer gives, or that no log names.
    What it gave is given again, unless it landed. The one run whose fetch of those files broke can give it again too.
  - **A lost head in a shallow clone, where every row that it shares with the Ledger has moved since.** The history
    between the two is cut, and no row of the same number, place and file is left to tie them: `DEC-4` is given twice,
    unless it landed.
  - **A clone's own grant that the Ledger lost**, once that clone has lost both its file of marks and git's log of the
    view. Among the objects its own commits do not count, since one of them may never have been pushed.
  - **A Ledger started again beside a lost one that no log names.** A head found among the objects does not count where
    it neither descends from the view or the mark nor shares a grant with them: a fork's upstream, or a Ledger set back
    to its first commit and granted on again before this clone read it.
  - **A mark and a view on two histories**, the Ledger then deleted. The question names the mark's last number, and
    the mark is put back. What the other history gave is given again, unless it landed. Where `tessr` said before the
    deletion that the remote carries another history, answer no, and start above every number given: `tessr ledger
    reset <key> --floor <a number above it> --plan`.
  - **Two clones that saw the same last number, one of them without an earlier adoption.** An adoption below the
    counter leaves the last number as it is, so both print `up to DEC-20`. Put back from the clone that lacks
    `DEC-10`, the Ledger lets another file that states 10 be adopted as `DEC-10`. Before the word is given, compare in
    each clone the `kept`, `retired` and `released` lines of `tessr ledger reset <key> --floor <a number above every
    one given> --plan`, which writes nothing, and answer `y` in the clone that lists them all.
  - **A number that no row and no floor holds, below the counter**, as after a reset with a `--floor`. A file written by
    hand that states it is adopted under it, though another document that never landed may have had it. The reset's plan
    says `not listed: any entry given after` its last number: until those documents have landed, adopt no file that
    states a number from the one after it to the floor.
  - **A Ledger published from Local mode whose publication this clone never saw land** (its read-back failed, or git's
    own fetch pruned the view beside a ref an older `tessr` left), then deleted on the remote. It still waits, so it
    is published with no question. After a publication that ended `E-ALLOC-REMOTE`, run `tessr system fetch` before
    anything else.
  - **An adoption killed, or refused for a full disk, between its push and that release**, right after a purge or a
    clear was undone (section 2, *The remote's record counts*). The file stays bound to a number another document may
    have. Where `tessr adopt` ended with no number printed, ask everyone who minted before you cite what `tessr resolve` says of that file.
  - **A mint refused there for a full disk** (no number is given twice). It names the numbers that are not its own, and
    no later run releases them: they stay `active`, and `tessr status` lists them as pending.
  - **A draft whose number only a lost Ledger could judge.** No clone and no remote holds the head that a purge or a
    clear deleted, so its validation stays refused `E-RESOLVE-SHALLOW`. Draft the document again: `tessr mint
    --provisional` gives it another id, then delete the first draft and change each Citation of its id. A drafted
    adoption takes another path too, or its row another title, since the Ledger holds the first place. The old number
    stays a gap.
  - **A Default branch renamed on the remote, the old one kept, and a Ledger rewound.** A mint does not ask the remote
    which branch is its default: a number that landed on the new branch alone is given again. A clone follows the
    change with `git remote set-head <remote> --auto`; a purge, a clear and a reset do ask.
  - **A clone with a non-empty `info/grafts`, and a Ledger rewound.** Git reads the grafts, so a number that landed and
    was then removed can be hidden, and a mint in that clone gives it again. `git replace --convert-graft-file` turns
    the grafts into replace refs, which no git that Tessera starts reads (ADR-5.2).
  - **An honest number taken back** (no number is given twice). A Ledger was rewound, then purged from a clone whose
    mark stood higher, and its head put back. A draft given a number above the deleted head, and not landed, gets a
    new one when its branch is validated again, though no other document had the old one. A `purged` line that names a
    commit that is no Ledger, which only a hand writes, is read in the same way. The validation prints the new number,
    and the old one is `released`. Cite the new number: the Citations in the validated branch follow, and those
    elsewhere are `E-CITE-RELEASED` until you change them.
  - **A clone put back from a backup** forgot each grant it saw since. So does one whose marks were rebuilt, `tessr
    system fetch --rebuild-marks`, after git's own fetch brought the damaged Ledger to its view. It refuses no Ledger
    that lost one, and its mint gives the number again where git holds no head that gave it. Before
    you mint in it, run `tessr system fetch` in a clone that was neither put back nor rebuilt: refused
    `E-ALLOC-REGRESSION` there, the Ledger lost a grant, and that refusal's `next:` repairs it.
  - **A copy that holds `refs/tessera/` too**, as `git clone --mirror` makes it. Both hold the same bytes, so to every
    reader each is the repository itself, and each grants the next number.
  - **A clone set to a fork, whose user pushes the Ledger there** as if it had been deleted: git keeps no trace of the
    URL a remote had, so the refusal states the condition and cannot check it (section 2).
  - **A wrong word**, whoever gives it, to start a Ledger or to put one back: from a clone that was behind, the numbers
    the others saw given are given again. It is worth what its speaker knows, and an agent that holds a pseudo-terminal
    can type `y`.
  - **A purge or a clear made in Local mode is unknown to the remote until that clone converges.** A Ledger that another
    clone starts first, with a word, gives its numbers again. Converge first in the clone that worked in Local mode:
    `tessr setup converge` there publishes what it recorded.
  - **A word that was true when it was given.** The push that starts a Ledger, or puts one back, lands only where the
    remote holds none. Held up on the way, it can land after another clone's Ledger was started and then deleted.
  - **A `--floor` below a number that was given.** A reset of a deleted Ledger counts from the number typed, and its
    numbers above it are given again. The plan says `not listed: any entry given after DEC-1`, with the Citations it
    finds of such numbers. Ask everyone who minted, and when in doubt type a far higher number: a gap costs nothing.
  - **A reset that joins two histories while a mint waits for its answer.** Two mints, one on each history, were each
    given `DEC-2`, and the reset releases it. Each finds its commit under the head it reads back, and prints `DEC-2`,
    exit 0. `tessr check` then refuses both files. Give each a new number: take the id out of its name and first line,
    then `tessr adopt <its path> --plan`.
  - **An older `tessr`** starts a Ledger with no question, puts back the one its own clone saw, takes a landed number,
    and reads a `map` by the id alone. Every other clone takes that Ledger as it finds it. No text of this build reaches
    a build already installed.
  - **Several clones in Local mode.** Each is its own authority, so each gives the next number, from the day the
    configuration that sets the mode reaches it. Publishing finds it (next).
  - **Two drafts that share a Provisional id and a title, or a place.** A clone put back from a backup, machines started
    from one image, or two clone parts that match by chance (6 hexadecimal digits, 24 bits) can write one id for two
    drafts, and the title tells them apart (section 2). Under one title nothing does, nor do two drafted adoptions of
    one path or of one row key: the second takes the first one's number. In a directory Registry both files then have
    one path, and git stops the second merge.
  - **Two drafts of one Provisional id that once had one title**, one of them retitled before the first validation.
    The earlier title still matches, so both get `DEC-1`; where both were retitled first, the second gets `DEC-2`. The
    validation's plan names the number: where another document has it already, draft yours again with `tessr mint
    --provisional`, and delete the first draft. Before the validation, change each Citation of the first draft's id to
    the new one: one left in the tree is `E-CITE-PROVISIONAL`, which refuses the validation, and its `next:`, `tessr
    sync`, is refused in its turn.
  - **`tessr relink`, given to another document.** The command says that the Entry is now that file, and records it.
    With `--now` it is recorded at once, for an Entry that has not landed too. `tessr` prints it alone only for a file
    that git shows to be the Entry's, that states the number of an unbound Entry, or that has the recorded title in the
    clone that gave the number (ADR-26.2.24.7). A copy of that clone shares its id, and gets the same line.
  - **One path adopted on two branches.** The second adoption is refused `E-ADOPT-KNOWN`, yet on its branch the file at
    that path reads as the Entry (ADR-5.2). git stops the second merge, where a person chooses which document stays.
- **Where a verdict can rest on a wrong Ledger:**
  - **A Ledger that lost the places it recorded**: one started again from the files, or rewound past a grant or a move,
    in a clone that never saw what was lost. It says no more which document an Entry had. Under `enforce = "new"`, an
    old Entry whose file states no number can then read as new, and be refused by the whole shape (ADR-21.2).
  - **A remote with no Ledger, where `check` reads the files alone.** Where the initialisation decides the tree
    (ADR-8.2), a retired Entry reads as bound, and a Citation of it passes. So it is in a fresh clone, or CI, of a
    repository whose Ledger was deleted. A landed number makes `check` say it (section 2). With none, the clone looks
    like a first installation, which needs that answer, and nothing says it. The MCP door gives none there (ADR-22.2.5).
  - **A Citation of a draft that stands on another branch**, where two documents had its Provisional id and one has
    its number. The Citation is rewritten to that number, the other document's, and nothing says so. No number is
    given twice. In a clone put back from a backup or made from an image, read each rewrite that `tessr sync --plan`
    lists.
  - **A High-water file that does not read.** The clone has lost its marks, so its reads take the view as it stands.
    Refusing them would save nothing: the rebuild takes its marks from that same view. Writes are refused
    `E-ALLOC-MARK`, and the rebuild says what is no longer protected (ADR-34.2.7).
- **Two clones that both ran Local mode and then add one remote** hold two histories; publishing
  refuses, and a human decides which history is kept.
- **Gaps are allowed** in every Registry's numbering: an abandoned branch's numbers stay owned.
- **A write that loses every race lasts as long as eight attempts take**, where that is more than the retry budget:
  the time before `E-ALLOC-CONTENTION` follows the machine, and has no bound in seconds.
- **Recovering a bad Ledger** (an adoption gone wrong, a lost or divergent history) is the reset
  red button's decision, which keeps this ADR's invariant: never twice.
- **Non-goal:** reusing or renumbering a number, ever.
- **Not measured yet:** GitLab, Bitbucket and Gitea's handling of custom refs; a remote reached over SSH, and
  `http.proactiveAuth`; a mint that pushes first, against any host; three clones minting at once against a hosted
  remote; one push of several ledgers, each with its own lease, against any hosted remote, and its cost there
  (RUL-207).

## 5. Alternatives rejected

- **A counter in a branch or in a file of the default branch.** Two branches allocate the same
  number and learn it at merge.
- **A central allocation service.** It adds a server, an account and a vendor between a team and
  its own repository.
- **A fixed count of retries, with the wait on the loser.** Measured to starve one clone; replaced
  by a time budget with the winner's wait.
- **A time budget alone.** It grants a slow machine fewer tries than a fast one, 3 at 12.8 s an attempt, and
  refuses mints the design grants (section 2, *The bound*).
- **A count of attempts alone.** On a fast machine eight attempts pass in under two seconds: a burst refuses a
  clone, as the fixed count did.
- **A higher default budget, or a budget raised for the Windows tests.** It moves the figure to the next slower
  machine, and a test that raises it no longer proves what a user's mint does.
- **The winner's wait sized on another clone's cycle.** A clone that loses every race writes nothing the winner
  can time (section 2, *Contention*).
- **A mint that pushes first whenever its clone holds a head.** Where several clones write a Registry, most mints
  then lose a push, and a mint costs more than one that fetches: modelled on GitHub's medians, 3.7 s against 3.3 s
  for four clones sharing a Registry, at any pace.
- **A view trusted for a time, and fetched again once it is old.** Age decides nothing. A head that moved costs one
  refused push, about 0.5 s, and a head that did not move saves a fetch of 0.70 s, so for a clone that writes a
  Registry alone no age makes the fetch the better bet; a clone that does not write it alone is told so by the
  Ledger's last two commits, at any age. An age would also need a clock and a record that outlive the engine. The
  first mint after a long idle therefore pushes first where section 2's conditions hold, and loses that one push
  where a colleague wrote meanwhile.
- **One push that names the expected head of every Ledger.** It cannot name a Ledger the view lacks, it needs a host
  that takes an atomic push, and it would fail a quiet Registry's mint on a busy one's grant.
- **A first push for every command that writes a Ledger.** Their plans read several ledgers and the Default branch,
  and a refusal computed on a view is one a fetch may lift.
- **The winner's wait capped, or taken before the mint's fetch.** Modelled on GitHub's medians, each is faster for
  two clones and refuses more mints of three: 2 % at a cap of 0.5 s.
- **The engine speaking git's protocol itself**, to carry the push and the read-back on one connection. Not taken: a
  budget of 2.5 s does not call for it, and the engine would own a wire client, its authentication and its proxies.
- **Silent offline fallback to provisional ids.** A team would discover drafts it never asked for;
  provisional is explicit.
- **A mint that finalises the pending drafts first.** It renames files the user did not ask to rename, prints
  the final ids once, in another command's output, and leaves the pair nowhere a later Citation can find it.
- **A clone's own record of every draft.** A draft committed on a branch that is not checked out could neither
  be synced nor skipped, and it blocked every mint of the clone. The same record kept for a text-keyed row
  alone made that draft invisible to every other clone and uncommittable.
- **Refusing a draft at its first commit.** Drafting was a single sitting on one machine, and every number
  was spent before anyone reviewed the work.
- **Granting drafts in creation order only.** The user who drafts a registry's first entries wants to say
  which is first, and creation order is an accident of the order they were written in.
- **A refused fetch that leaves the view where it was.** The view would hold a good head, so the next read would
  answer with no trace of the refusal, and git's own fetch would write the bad head all the same.
- **Every read at the mark, whatever the view holds.** Where the remote holds another history, one number names two
  documents and this clone knows it: the gate would pass a Citation that means another document to the rest of the
  team. A model of three clones and one rewind reaches it in five steps (TLC, 2026-12-23).
- **A question for a remote's first Ledger alone, and evidence for a later one**: a number that a landed file cites, the
  files that `citations` sets aside included. A Ledger deleted beside another, its numbers cited nowhere, started again in
  silence, and each list of files needed its own rule, refusal and `next:`. A person asked in every case decides without
  them.
- **A grant that passes over a landed number instead of refusing.** It would refuse nobody. After a rewind, though, it
  would go on above the greatest number that landed, over grants that never did, and nobody would learn that the Ledger
  is damaged. After a hand-written 9000, it would number from 9001 for good.
- **A refusal of every grant while a name holds a number that the declaration does not read.** One old `.rst` file would
  stop each mint of a repository until somebody converted it.
- **A counter raised above the greatest number that a name holds.** One file named `9000-map.txt` would number from 9001
  for good.
- **A mark in the configuration that says the ledgers were started.** Every repository would land one more commit, and a
  copy made before it would still show nothing.
- **No question in the clone that declared the registries.** An adoption proposed from a fork is declared in a clone
  whose `origin` is the fork.
- **A bare `tessr setup converge` read as the word.** Users run it after each change of the configuration, and on a copy
  it is the command that starts the second numbering.
- **The remote's URL recorded in the configuration.** A clone over SSH, one over HTTPS, a renamed repository and a mirror
  name one remote by different URLs, and each would be refused.
- **A put-back that stays a printed push, under a condition** such as `in the clone that saw the greatest number`. An
  agent runs the push it reads, and the clone that is told to run it cannot see that it is behind.
- **A put-back by `tessr ledger reset` alone.** Its digest is already a person's word. A reset releases each active row
  whose document states no number (RUL-53), so every deleted ref would cost each such Entry its number. It is the way
  out only where the clone that saw the most is gone.
- **A question that takes a number**, to put the head back and count from there. No Entry would lose its number. It
  would add an act to the Ledger and an input to the question, for a case that needs the ref deleted and the best clone
  lost too.
- **A removed row that leaves its place free.** A task that comes back would keep its title. On a throwaway repository,
  `fix login`, removed and minted again, was given `WIP-2`. Once it landed, the check called its row unregistered, and
  `tessr sync` recorded `WIP-2` removed by the commit that had removed `WIP-1`.
- **A Citation of an id with two numbers rewritten to the first.** The rewrite would name another document in half the
  cases, and pass every check.
- **A clone id that changes with the machine**, read from its host name or its boot. A laptop's changes on every restart
  or network, and two containers of one image can share both. A longer clone part changes nothing for a copy: it is
  copied too.
- **A refusal for a Provisional id that another title holds in the `map`.** The person can do nothing but draft again,
  which is what a new number does without them.
- **A refusal for a Ledger below a floor or a clear's counter.** Its repair would be a push that raises the counter,
  which the next grant makes by itself.

## 6. Acceptance criteria

- AC-8 — Atomic mint, two clones
- AC-9 — Atomic mint, one clone
- AC-10 — False-win guard
- AC-11 — Regression refused
- AC-12 — Provisional
- AC-13 — Mint output
- AC-19 — Local mode
- AC-165 — Every Ledger row records its grant date
- AC-273 — A Ledger that moved backwards stops every side effect of a clone that saw it, and a reset still runs
- AC-274 — A mint never finalises a draft, and a draft never blocks a mint
- AC-275 — sync grants each Provisional id its number once, from the working tree, and records it in the Ledger's map
- AC-630 — A sync stopped after a grant, at any step, loses no document, and the next sync finishes what it began
- AC-633 — A High-water mark that cannot be written after a grant is said with the number, and moves before the next fetch
- AC-636 — A number that only a Ledger head git still holds in the clone records is given to nobody else, though no command read that head
- AC-631 — A mint whose Entry cannot be written says which number was granted and what to write
- AC-276 — sync rewrites every Citation of the drafts it grants, and every stale Citation
- AC-277 — A draft's verdict in every tree: stale once the Ledger maps it, a notice on a branch, refused where it lands
- AC-246 — A publish is judged by its read-back, and a publish that lands in part says what landed and what to do
- AC-460 — A clone that finds no Ledger for a Registry whose history shows it granted numbers refuses before it grants, and names the draft
- AC-627 — No Ledger starts without a person's word, the first or a later one, and no message gives that word for them
- AC-621 — No number is given below one that landed above the Ledger's counter
- AC-draft-38e81b-2 — No grant gives a number that a document of the folder bears or holds in its name
- AC-628 — While this clone's view of a Ledger is neither at nor after the newest head this clone saw, no answer rests on it, and a fetch that brings one ends the refusal
- AC-625 — Two documents under one Provisional id are given two numbers, and a draft validated twice is given one
- AC-626 — A place holds one Entry: no number is given for a path or a row key that the Ledger already holds
- AC-464 — The first grant of a prefix whose tree shows another numbering of it is refused, its next: the move into the Registry, and classifying the evidence lifts it
- AC-470 — No two refs Tessera writes differ only in case
- AC-471 — A Ledger push takes effect only on the head it was built on: a remote that holds another head, or none, keeps its ref
- AC-472 — A mint pushes on the Ledger head its clone holds, with no fetch first, where the clone wrote that head and its parent
- AC-473 — A mint whose Ledger head is behind the remote's loses one push and nothing else: it then grants as a mint that fetches first, and never a number twice
- AC-474 — The winner's wait is taken only while another clone is writing: a head another clone granted earlier starts none
- AC-475 — A mint against a hosted remote takes at most 2.5 s at the median, where its clone holds the Ledger's head
- AC-494 — A write of a Ledger that landed is won when another clone's write stands on it at the read-back
- AC-520 — A lost race is refused only once the retry budget has passed and eight attempts have lost, and a write that goes on retrying tells every waiting client
- AC-534 — A draft mint runs no git command against the remote, and a Ledger regressed there is found by the validation
- AC-535 — A command that writes several ledgers in one step pushes them in one push, each with its own lease, and reads them back once
- AC-536 — A write of several ledgers that lands in part grants every number once and loses none, and its next attempt grants only what did not land
