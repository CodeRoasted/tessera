--------------------------- MODULE NumberGrants ---------------------------
(* CAN ONE NUMBER BE GIVEN TO TWO DOCUMENTS?                                *)
(*                                                                          *)
(* A Registry's numbers are granted by its Ledger, a chain of commits that  *)
(* one ref of the team's remote names. Each clone adds a commit by a push,  *)
(* and the remote takes one push at a time. ADR-2.2 says how a clone does   *)
(* it, what it checks first, and what it does when a Ledger goes wrong.     *)
(*                                                                          *)
(* This file describes that method as a small machine: a few facts, and the *)
(* steps that change them. A checker, TLC, takes the steps in every         *)
(* possible order and looks for an order that breaks a promise. If there is *)
(* one, TLC prints it step by step.                                         *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - Once. A number is granted to one holder, and never to a second one.    *)
(* - Told. The same, for the grants that were reported as won alone.        *)
(* - Reported. A mint that reports success is in the Ledger: the remote's   *)
(*   ref held the commit that grants it.                                    *)
(* - Kept. That commit is still in the Ledger the remote serves. No Ledger  *)
(*   can promise it once somebody rewinds or deletes the ref.               *)
(* - DraftOnce. A draft gets one number, whichever clone validates it.      *)
(* - TrueLoss. A mint that is told it lost was not in the Ledger then.      *)
(* - Exact. The ref moves only from the commit a push was built on.         *)
(* - Seen. A clone never grants a number that it saw granted to another     *)
(*   holder, whatever happened to the remote.                               *)
(* - Landed. A mint never grants a number that the Default branch it read   *)
(*   shows on another document. A mint that fetches first reads it before   *)
(*   its push, one that pushes first reads it in its read-back.             *)
(* - LandedToo. The same, with the read-back of every mint compared. The    *)
(*   design does not promise it: see trace-landed-between.cfg.              *)
(* Once, Told and Kept fail once a remote is rewound: the trace-*.cfg files *)
(* show how. Seen, Landed, Reported and Exact are what stays true there.    *)
(* ToldAfterLanding is Told, looked at only where an older copy took back a *)
(* document that had landed: trace-whole-copy.cfg.                          *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED, and the record that states it.                *)
(* - The remote changes one ref in one step, and only if it holds the value *)
(*   the push names. ADR-2.2 (The push is an exact compare-and-swap).       *)
(* - A push arrives late, or never, and its sender cannot tell. ADR-2.2     *)
(*   says only that the exit status never decides. NO RECORD SAYS that the  *)
(*   remote may take a push after the read-back that looked for it.         *)
(* - A fetch reads the Ledger and the Default branch at one moment. ADR-2.2 *)
(*   says that one fetch brings both, and that one ref may be read a moment *)
(*   before the other: the model is simpler than the design here.           *)
(* - A crash does not lose the High-water mark. ADR-2.2 says that each      *)
(*   clone keeps it, and AC-194 that such a file is written with fsync. NO  *)
(*   RECORD SAYS that it is on the disk before the mint answers.            *)
(* - Each commit is a new object: ADR-2.2 (a nonce drawn for this push).    *)
(*   The first commit of a Ledger is the exception: two clones build the    *)
(*   same one. ADR-2.2 (The initial commit is byte-deterministic).          *)
(* - One clone does one thing at a time: ADR-2.2 (Local mode), RUL-4.       *)
(* - A deletion or a rewind of the ref is made by somebody else, at any     *)
(*   moment, and leaves the clones as they are. ADR-2.4.                    *)
(* - Every later commit carries the drafts' map: ADR-2.2. NO RECORD SAYS    *)
(*   that the commit of a reset carries the maps of all that it joins.      *)
(* - Two drafts have two Provisional ids. ADR-2.4 states the odds that they *)
(*   do not.                                                                *)
(* - Who starts a Ledger knows whether one gave numbers before. ADR-2.2 (No *)
(*   Ledger starts without a person's word), and ADR-2.4 (A wrong word).    *)
(* - That answer is still true when the push it allows arrives (SlowStart). *)
(*   NO RECORD STATES IT.                                                   *)
(* - Who puts a lost Ledger back holds its newest head (AnyPutsBack). NO    *)
(*   RECORD STATES IT.                                                      *)
(* - Every clone runs a tessr that follows these rules. ADR-2.4 (An older   *)
(*   tessr).                                                                *)
(* - A number in a document of the Default branch was granted: nobody wrote *)
(*   one by hand. ADR-2.2 says what happens then, and the model does not.   *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code. Tests do that.                                               *)
(* - Anything larger than the limits of the .cfg files.                     *)
(* - That a mint ends: how many times it tries (RUL-201), who waits (RUL-19)*)
(*   and whether a clone starves. Here a mint may give up at any moment.    *)
(* - Local mode and its publication, a purge and its floor, a clear and its *)
(*   witness, the Horizon, retirement, a second Registry, the names of the  *)
(*   Global registry, and the adoption of files that state a number.        *)
(* - Two remotes: a fork, or a copy made with git clone --mirror.           *)
(* - The reset ref beside the Ledger ref (ADR-13.2): both land, or neither. *)
(* - The condition that a mint pushes first only where its clone wrote the  *)
(*   last two commits. It is there for speed. Here a mint may always push   *)
(*   first, which allows more orders than the design does.                  *)
(* - The moment between a fetch and the move of the mark. A crash there     *)
(*   leaves the clone as it was, and the next fetch begins again.           *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from a release of            *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-mint.cfg NumberGrants.tla         *)
(* The first two lines of each .cfg file say what to expect and what it     *)
(* tries. A pass-*.cfg must end with "No error has been found". A           *)
(* broken-*.cfg takes away one rule and must end in an error that says      *)
(* "violated". With Broken = "none" the same file must pass. A trace-*.cfg  *)
(* keeps every rule and shows how a promise fails all the same. The longest *)
(* run took under five minutes with one worker. TLC 1.7.4 can miss a fault  *)
(* (tlaplus/tlaplus issue 1515), so run a changed model on a 1.8.0 build    *)
(* too. The two must agree.                                                 *)
(*                                                                          *)
(* HOW TO READ THE REST. The last block of the first page of                *)
(* ../kept-answer/KeptAnswer.tla explains the signs.                        *)
EXTENDS Naturals, FiniteSets, Sequences, TLC

CONSTANTS Clones,       \* the clones, each with one engine
          Shared,       \* stands for "any clone": a draft is on a branch, and any clone may validate it
          MaxAsks,      \* mints that one clone asks for
          MaxDrafts,    \* drafts on the shared branch
          MaxCommits,   \* Ledger commits built in one history, the first one included
          MaxCrashes,
          MaxResets,
          MaxRewinds,   \* times the remote's Ledger is restored from an older copy
          MaxDeletes,   \* times the remote's Ledger is deleted
          MayLose,      \* whether a push may arrive after its sender stopped waiting, or never
          MayLand,      \* whether documents land on the Default branch
          CopyIsWhole,  \* whether the older copy takes the Default branch back too
          Started,      \* whether the Ledger is there at the beginning
          SlowStart,    \* whether the push that starts a Ledger may arrive late
          AnyPutsBack,  \* whether a clone that is behind may put its own head back, or reset from it
          CompareAll,   \* whether every mint compares its read-back with the Default branch, which is not the design
          Broken        \* "none", or the one rule or assumption taken away

(* A holder is a document that asks for a number: <<clone, k>> for a mint,  *)
(* <<Shared, k>> for a draft.                                               *)
Mints == Clones \X (1..MaxAsks)
Drafts == {Shared} \X (1..MaxDrafts)

VARIABLES
  commits,   \* every Ledger commit built, in order, see below. A commit is named by its place, and 0 is no commit
  ref,       \* the commit the remote's ref names
  held,      \* the commits the remote's ref named at some moment, or their ancestors
  wire,      \* the pushes on their way: pairs <<sender, commit>>
  main,      \* the Default branch: pairs <<number, holder>>
  told,      \* the grants reported as won: pairs <<number, holder>>
  settled,   \* pairs <<clone, draft>>: this clone gave that draft its number
  at,        \* what each clone does and knows, see below
  left,      \* what may still go wrong: crash, reset, rewind, delete
  slips      \* the promises that a step broke, and whether an older copy took a landed document back

(* A commit's fields. "gives" are the grants it makes, "map" the drafts the *)
(* chain has granted, "rows" the numbers whose document is still tied to    *)
(* them, "line" its ancestors and itself, "on" the commit it replaces.      *)
(*                                                                          *)
(* A clone's fields.                                                        *)
(*   pc      idle, ready (it read the ref and checked it), sent, won,       *)
(*           planned and resent (a reset), starting (the first commit)      *)
(*   base    the head it builds on                                          *)
(*   branch  the Default branch as its last fetch brought it                *)
(*   mark    its High-water mark                                            *)
(*   knows   every grant it ever saw. No rule reads it: only Seen does      *)
(*   job     "mint" or "sync", and batch, the holders this cycle serves     *)
(*   mine    the commit it pushed                                           *)
(*   first   it pushed with no fetch before                                 *)
(*   won     the grants it will report                                      *)

vars == <<commits, ref, held, wire, main, told, settled, at, left, slips>>

Max(S) == IF S = {} THEN 0 ELSE CHOOSE n \in S : \A m \in S : m <= n
Numbers(pairs) == {p[1] : p \in pairs}
Line(i) == IF i = 0 THEN {} ELSE commits[i].line
Count(i) == IF i = 0 THEN 0 ELSE commits[i].count
Map(i) == IF i = 0 THEN {} ELSE commits[i].map
Rows(i) == IF i = 0 THEN {} ELSE commits[i].rows
Granted(i) == UNION {commits[j].gives : j \in Line(i)}

Calm == [pc |-> "idle", base |-> 0, branch |-> {}, mark |-> 0, knows |-> {}, job |-> "", batch |-> {},
         mine |-> 0, first |-> FALSE, won |-> {}]
Rest(c) == [Calm EXCEPT !.mark = at[c].mark, !.knows = at[c].knows]

FirstCommit(n, b) == [kind |-> "first", on |-> 0, line |-> {n}, count |-> Max(Numbers(b)), gives |-> {},
                      map |-> {}, rows |-> Numbers(b)]

Init ==
  /\ commits = IF Started THEN <<FirstCommit(1, {})>> ELSE <<>>
  /\ ref = IF Started THEN 1 ELSE 0
  /\ held = IF Started THEN {1} ELSE {}
  /\ wire = {} /\ main = {} /\ told = {} /\ settled = {}
  /\ at = [c \in Clones |-> Calm]
  /\ left = [crash |-> MaxCrashes, reset |-> MaxResets, rewind |-> MaxRewinds, delete |-> MaxDeletes]
  /\ slips = {}

---------------------------------------------------------------------------
(* THE REMOTE. A push waits on the wire until the remote takes or refuses   *)
(* it. A push that never arrives is one that waits there for ever, and with *)
(* MayLose its sender goes on without it.                                   *)

Accepts(i) ==
  LET new == commits[i] IN
  CASE Broken = "pushed by force" -> TRUE
    [] Broken = "a reset pushed by force" /\ new.kind = "reset" -> TRUE
    [] Broken = "a plain push" -> ref = 0 \/ ref \in new.line
    [] OTHER -> ref = new.on

(* The commit j replaces is behind the head r, which only grows from now    *)
(* on: the push of j is refused whenever it arrives. It is taken off the    *)
(* wire at once, so that TLC has fewer orders to try. For the same reason a *)
(* push that has no hope when it is sent is left out: its read-back would   *)
(* bring what a fetch brings, and the clone may fetch instead.              *)
Hopeless(on, r) == Broken = "none" /\ left.rewind = 0 /\ left.delete = 0 /\ on # r /\ on \in Line(r) \cup {0}

Deliver(w) ==
  LET i == w[2] IN
  /\ w \in wire
  /\ IF Accepts(i)
     THEN /\ ref' = i /\ held' = held \cup commits[i].line
          /\ wire' = {v \in wire \ {w} : ~Hopeless(commits[v[2]].on, i)}
          /\ slips' = IF ref = commits[i].on THEN slips ELSE slips \cup {"Exact"}
     ELSE wire' = wire \ {w} /\ UNCHANGED <<ref, held, slips>>
  /\ UNCHANGED <<commits, main, told, settled, at, left>>

(* Somebody restores the remote from an older copy. The Default branch goes *)
(* back with it, or stays.                                                  *)
Rewind(i) ==
  /\ left.rewind > 0 /\ i \in held \ {ref}
  /\ left' = [left EXCEPT !.rewind = @ - 1]
  /\ ref' = i /\ main' = IF CopyIsWhole THEN {p \in main : p[1] <= Count(i)} ELSE main
  /\ slips' = IF main' = main THEN slips ELSE slips \cup {"a landed document went back"}
  /\ UNCHANGED <<commits, held, wire, told, settled, at>>

Delete ==
  /\ left.delete > 0 /\ ref # 0
  /\ left' = [left EXCEPT !.delete = @ - 1] /\ ref' = 0
  /\ UNCHANGED <<commits, held, wire, main, told, settled, at, slips>>

(* A document lands under the number that was reported for it.              *)
Land(p) ==
  /\ MayLand /\ p \in told \ main /\ main' = main \cup {p}
  /\ UNCHANGED <<commits, ref, held, wire, told, settled, at, left, slips>>

---------------------------------------------------------------------------
(* A MINT, AND A VALIDATION. Both fetch, build, push, read back and report. *)

(* Any request may have come, or not yet, when a cycle builds its commit:   *)
(* the cycle serves the first ones that wait, however many. Requests of one *)
(* clone differ by their number alone, so the smaller ones come first.      *)
Served(h) == \E p \in told : p[2] = h
Waiting(c, job) ==
  IF job = "mint" THEN {h \in Mints : h[1] = c /\ ~Served(h)}
                  ELSE {h \in Drafts : <<c, h>> \notin settled}
Batches(c, job) ==
  {b \in SUBSET Waiting(c, job) : b # {} /\ \A h \in b, g \in Waiting(c, job) : g[2] < h[2] => g \in b}

(* What a clone does with the head it fetched: it refuses one that is not   *)
(* its mark or a descendant of it.                                          *)
InLine(c) == at[c].mark = 0 \/ at[c].mark \in Line(ref) \/ Broken = "the mark is not checked"

(* No number below one that landed above the counter.                       *)
LandedAbove(b, i) == Max(Numbers(b)) > Count(i) /\ Broken # "landed numbers are not read"

Fetch(c) ==
  /\ at[c].pc = "idle" /\ Waiting(c, "mint") \cup Waiting(c, "sync") # {}
  /\ ref # 0 /\ InLine(c) /\ ~LandedAbove(main, ref)
  /\ at' = [at EXCEPT ![c].pc = "ready", ![c].base = ref, ![c].branch = main,
                      ![c].mark = ref, ![c].knows = @ \cup Granted(ref)]
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, left, slips>>

(* The numbers follow the counter, in the order of the requests. A draft    *)
(* that the map holds keeps its number.                                     *)
Place(h, batch) == Cardinality({g \in batch : g[2] <= h[2]})
Grants(batch, i) == {<<Count(i) + Place(h, batch), h>> : h \in batch}
New(batch, i) == IF Broken = "the map is not read" THEN batch ELSE {h \in batch : \A p \in Map(i) : p[2] # h}

(* Two drafts that carry one Provisional id: the second is taken for the    *)
(* first.                                                                   *)
Found(batch, i) ==
  IF Broken = "two drafts with one id" THEN {<<p[1], h>> : p \in Map(i), h \in batch}
                                       ELSE {p \in Map(i) : p[2] \in batch}

Push(c, i, job, batch, first) ==
  LET new   == IF Broken = "two drafts with one id" /\ job = "sync"
               THEN (IF Map(i) = {} THEN {CHOOSE h \in batch : TRUE} ELSE {}) ELSE New(batch, i)
      gives == Grants(new, i)
      n     == Len(commits) + 1
  IN
  /\ IF new = {}                                       \* every draft has its number: nothing to push
     THEN /\ at' = [at EXCEPT ![c].pc = "won", ![c].job = job, ![c].batch = batch, ![c].won = Found(batch, i)]
          /\ UNCHANGED <<commits, wire, slips>>
     ELSE /\ n <= MaxCommits /\ ~Hopeless(i, ref)
          /\ commits' = Append(commits,
               [kind |-> "grant", on |-> i, line |-> Line(i) \cup {n}, count |-> Count(i) + Cardinality(new),
                gives |-> gives, map |-> Map(i) \cup {p \in gives : p[2] \in Drafts}, rows |-> Rows(i) \cup Numbers(gives)])
          /\ wire' = wire \cup {<<c, n>>}
          /\ at' = [at EXCEPT ![c].pc = "sent", ![c].job = job, ![c].base = i, ![c].batch = batch,
                              ![c].mine = n, ![c].first = first]
          /\ slips' = slips
               \cup (IF \E p \in gives, q \in at[c].knows : p[1] = q[1] /\ p[2] # q[2] THEN {"Seen"} ELSE {})
               \cup (IF ~first /\ \E p \in gives, q \in at[c].branch : p[1] = q[1] /\ p[2] # q[2] THEN {"Landed"} ELSE {})
  /\ UNCHANGED <<ref, held, main, told, settled, left>>

Send(c) ==
  /\ at[c].pc = "ready"
  /\ \E job \in {"mint", "sync"} : \E b \in Batches(c, job) : Push(c, at[c].base, job, b, FALSE)

(* A mint that pushes first builds on the head at its clone's mark. The     *)
(* second case is broken-first-behind-mark.cfg: git's own fetch left the    *)
(* clone's view behind its mark, and the mint builds on that view.          *)
SendFirst(c) ==
  /\ at[c].pc = "idle"
  /\ LET i == IF Broken = "the first push is built behind the mark" THEN ref ELSE at[c].mark
     IN i # 0 /\ \E b \in Batches(c, "mint") : Push(c, i, "mint", b, TRUE)

(* The read-back is a fetch. It checks the mark, moves it, and decides from *)
(* the ref alone whether the commit is in the Ledger.                       *)
IsIn(i) ==
  CASE Broken = "a win is the ref at the commit itself" -> ref = i
    [] Broken = "no nonce" -> \E j \in Line(ref) : commits[j].on = commits[i].on /\ commits[j].count = commits[i].count
    [] OTHER -> i \in Line(ref)
Arrived(c, i) == <<c, i>> \notin wire \/ MayLose
LateAsks(c) == {<<Count(at[c].mine) + 1, h>> : h \in Waiting(c, "mint") \ at[c].batch}

Seeing(c) == [at[c] EXCEPT !.mark = ref, !.base = ref, !.branch = main, !.knows = @ \cup Granted(ref),
                           !.mine = 0, !.first = FALSE]

ReadBack(c) ==
  LET i == at[c].mine IN
  /\ at[c].pc = "sent" /\ Broken # "a push is a win"
  /\ Arrived(c, i)
  /\ at' = [at EXCEPT ![c] =
       CASE ref = 0 \/ ~InLine(c) -> Rest(c)                              \* E-ALLOC-REGRESSION
         [] IsIn(i) /\ (at[c].first \/ CompareAll) /\ (LandedAbove(main, ref)
              \/ (Broken # "landed numbers are not read" /\ Numbers(commits[i].gives) \cap Numbers(main) # {}))
              -> [Rest(c) EXCEPT !.mark = ref, !.knows = @ \cup Granted(ref)]    \* E-ALLOC-LANDED, a gap
         [] IsIn(i) -> [Seeing(c) EXCEPT !.pc = "won", !.first = at[c].first, !.won =
              IF at[c].job = "sync" /\ Broken # "the map is not read" THEN Found(at[c].batch, i)
              ELSE commits[i].gives \cup (IF Broken = "a late request takes the grant" THEN LateAsks(c) ELSE {})]
         [] LandedAbove(main, ref) -> [Rest(c) EXCEPT !.mark = ref, !.knows = @ \cup Granted(ref)]
         [] OTHER -> [Seeing(c) EXCEPT !.pc = "ready", !.job = "", !.batch = {}]]     \* lost: it tries again
  /\ slips' = IF ref # 0 /\ InLine(c) /\ ~IsIn(i) /\ i \in Line(ref) THEN slips \cup {"TrueLoss"} ELSE slips
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, left>>

(* Only for broken-no-read-back.cfg: the push was sent, so it won.          *)
Assume(c) ==
  /\ Broken = "a push is a win" /\ at[c].pc = "sent"
  /\ at' = [at EXCEPT ![c].pc = "won", ![c].won = commits[at[c].mine].gives]
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, left, slips>>

Report(c) ==
  /\ at[c].pc = "won"
  /\ told' = told \cup at[c].won
  /\ settled' = settled \cup {<<c, h>> : h \in {g \in at[c].batch : g[1] = Shared}}
  /\ at' = [at EXCEPT ![c] = Rest(c)]
  /\ UNCHANGED <<commits, ref, held, wire, main, left, slips>>

(* E-ALLOC-CONTENTION. The user may ask again.                              *)
GiveUp(c) ==
  /\ at[c].pc \in {"ready", "planned"} /\ at' = [at EXCEPT ![c] = Rest(c)]
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, left, slips>>

(* The engine dies. Its push may still be on the wire. The user asks again. *)
(* Between its fetch and its push, GiveUp has the same effect.              *)
Crash(c) ==
  /\ left.crash > 0 /\ at[c].pc \notin {"idle", "ready"} /\ left' = [left EXCEPT !.crash = @ - 1]
  /\ at' = [at EXCEPT ![c] = IF Broken = "a crash loses the mark" THEN [Rest(c) EXCEPT !.mark = 0] ELSE Rest(c)]
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, slips>>

---------------------------------------------------------------------------
(* THE START OF A LEDGER. The remote holds none, and this clone never saw   *)
(* one. A person says whether one ever gave numbers.                        *)

WordIsYes == (\A i \in held : commits[i].gives = {}) \/ Broken = "nobody is asked"

(* Two clones that start one Ledger build the same commit.                  *)
Start(c) ==
  LET same == {i \in 1..Len(commits) : commits[i].kind = "first" /\ commits[i].count = Max(Numbers(main))}
      n    == IF same = {} THEN Len(commits) + 1 ELSE CHOOSE i \in same : TRUE
  IN
  /\ at[c].pc = "idle" /\ ref = 0 /\ (at[c].mark = 0 \/ Broken = "the mark is not checked")
  /\ Waiting(c, "mint") \cup Waiting(c, "sync") # {}
  /\ WordIsYes /\ n <= MaxCommits
  /\ commits' = IF same = {} THEN Append(commits, FirstCommit(n, main)) ELSE commits
  /\ IF SlowStart
     THEN wire' = wire \cup {<<c, n>>} /\ at' = [at EXCEPT ![c].pc = "starting", ![c].mine = n] /\ UNCHANGED <<ref, held>>
     ELSE ref' = n /\ held' = held \cup {n} /\ UNCHANGED <<wire, at>>
  /\ UNCHANGED <<main, told, settled, left, slips>>

StartReadBack(c) ==                                    \* another clone's Ledger does as well
  /\ at[c].pc = "starting" /\ Arrived(c, at[c].mine)
  /\ at' = [at EXCEPT ![c] = IF ref = 0 THEN Rest(c) ELSE [Rest(c) EXCEPT !.mark = ref, !.knows = @ \cup Granted(ref)]]
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, left, slips>>

---------------------------------------------------------------------------
(* REPAIRS, each by a person.                                               *)

(* No clone holds a newer head than this one.                               *)
Newest(c) == AnyPutsBack \/ \A d \in Clones : at[d].mark \in Line(at[c].mark) \cup Line(ref) \cup {0}

(* The plain push that E-ALLOC-REGRESSION names. git takes it if the ref is *)
(* gone, or stands at an ancestor.                                          *)
PutBack(c) ==
  /\ at[c].pc = "idle" /\ at[c].mark # 0 /\ Newest(c)
  /\ ref = 0 \/ (ref # at[c].mark /\ ref \in Line(at[c].mark))
  /\ ref' = at[c].mark
  /\ UNCHANGED <<commits, held, wire, main, told, settled, at, left, slips>>

(* A reset joins the remote's head and the clone's last-seen head, counts   *)
(* from the greatest number either shows, or the Default branch shows, and  *)
(* releases some documents: they lose their number, and nobody gets it.     *)
ResetPlan(c) ==
  /\ left.reset > 0 /\ at[c].pc = "idle" /\ (ref # 0 \/ at[c].mark # 0) /\ Newest(c)
  /\ left' = [left EXCEPT !.reset = @ - 1]
  /\ at' = [at EXCEPT ![c].pc = "planned", ![c].base = ref, ![c].branch = main]
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, slips>>

ResetPush(c, releases) ==
  LET i    == at[c].base
      m    == IF Broken = "a reset forgets the last-seen head" THEN 0 ELSE at[c].mark
      n    == Len(commits) + 1
      kept == IF releases THEN {} ELSE Rows(i) \cup Rows(m)
  IN
  /\ at[c].pc = "planned" /\ n <= MaxCommits /\ ~Hopeless(i, ref)
  /\ commits' = Append(commits,
       [kind |-> "reset", on |-> i, line |-> Line(i) \cup Line(m) \cup {n},
        count |-> IF Broken = "a reset frees the numbers it releases" THEN Max(kept)
                  ELSE Max({Count(i), Count(m)} \cup Numbers(at[c].branch)),
        gives |-> {}, map |-> Map(i) \cup Map(m), rows |-> kept])
  /\ wire' = wire \cup {<<c, n>>}
  /\ at' = [at EXCEPT ![c].pc = "resent", ![c].mine = n]
  /\ UNCHANGED <<ref, held, main, told, settled, left, slips>>

ResetReadBack(c) ==
  /\ at[c].pc = "resent" /\ Arrived(c, at[c].mine)
  /\ at' = [at EXCEPT ![c] = IF at[c].mine \in Line(ref)
                             THEN [Rest(c) EXCEPT !.mark = ref, !.knows = @ \cup Granted(ref)] ELSE Rest(c)]
  /\ UNCHANGED <<commits, ref, held, wire, main, told, settled, left, slips>>

---------------------------------------------------------------------------
(* ALL THE STEPS TOGETHER.                                                  *)

Clone(c) == \/ Fetch(c)
            \/ Send(c) \/ SendFirst(c) \/ ReadBack(c) \/ Assume(c) \/ Report(c) \/ GiveUp(c) \/ Crash(c)
            \/ Start(c) \/ StartReadBack(c)
            \/ PutBack(c) \/ ResetPlan(c) \/ (\E r \in BOOLEAN : ResetPush(c, r)) \/ ResetReadBack(c)
Next == \/ \E w \in wire : Deliver(w)
        \/ \E i \in held : Rewind(i)
        \/ Delete
        \/ \E p \in told : Land(p)
        \/ \E c \in Clones : Clone(c)

Spec == Init /\ [][Next]_vars

---------------------------------------------------------------------------
(* THE PROMISES of the first page, as TLC checks them.                      *)

AllGrants == told \cup UNION {commits[i].gives : i \in held}

Once == \A p, q \in AllGrants : p[1] = q[1] => p[2] = q[2]
Told == \A p, q \in told : p[1] = q[1] => p[2] = q[2]
ToldAfterLanding == "a landed document went back" \in slips => Told
Reported == \A p \in told : \E i \in held : p \in commits[i].gives
Kept == \A p \in told : p \in Granted(ref)
DraftOnce == \A p, q \in AllGrants : (p[2] = q[2] /\ p[2] \in Drafts) => p[1] = q[1]
TrueLoss == "TrueLoss" \notin slips
Exact == "Exact" \notin slips
Seen == "Seen" \notin slips
AtWin(c) == at[c].pc = "won" /\ \E p \in at[c].won, q \in at[c].branch : p[1] = q[1] /\ p[2] # q[2]
Landed == "Landed" \notin slips /\ \A c \in Clones : at[c].first => ~AtWin(c)
LandedToo == \A c \in Clones : ~AtWin(c)

(* Not promises: each must be violated, or the runs above prove nothing.    *)
NeverTwoClones == ~\E p, q \in told : p[2][1] # q[2][1]

(* Two clones differ by their name alone.                                   *)
Alike == Permutations(Clones)
===========================================================================
