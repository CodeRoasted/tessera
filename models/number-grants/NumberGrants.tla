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
(* - Kept. That commit is still in the Ledger the remote serves.            *)
(* - DraftOnce. A draft gets one number, whichever clone validates it.      *)
(* - TrueLoss. A mint that is told it lost was not in the Ledger then.      *)
(* - Exact. A grant moves the ref only from the commit it was built on.     *)
(* - Seen. A clone never grants a number that it saw granted to another     *)
(*   holder, whatever happened to the remote.                               *)
(* - SeenWon. Nor does it report such a number, once its read-back shows it.*)
(* - Landed. No act reports a number that the Default branch, as its last   *)
(*   fetch brought it, states in another document.                          *)
(* - LandedRow. A document that was given its number and landed with it      *)
(*   keeps it: no relink gives the number to another file.                  *)
(* - Shown. Where a number landed, not even a wrong word starts a second    *)
(*   Ledger that repeats one.                                               *)
(* What stays true after each accident is in the INVARIANTS line of the     *)
(* pass-*.cfg file that lets it happen.                                     *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED, and the record that states it.                *)
(* - The remote changes one ref in one step, and only if it holds the value *)
(*   the push names. ADR-2.2 (The push is an exact compare-and-swap).       *)
(* - A push arrives late, or never, and its sender cannot tell. ADR-2.4     *)
(*   says it of a push that a word allowed (held up on the way), and no     *)
(*   record says it of a mint's.                                            *)
(* - A fetch reads the Ledger, the floor and the Default branch at one      *)
(*   moment. ADR-2.2 (One fetch brings both) lets one ref be read a moment  *)
(*   before the other: the model is simpler than the design here.           *)
(* - The High-water mark is on the disk before the command answers.         *)
(*   ADR-2.2 (A high-water mark per clone).                                 *)
(* - Each commit is a new object: ADR-2.2 (a nonce drawn for this push).    *)
(*   The first commit of a Ledger is the exception: two clones build the    *)
(*   same one. ADR-2.2 (The initial commit is byte-deterministic).          *)
(* - One clone does one thing at a time: ADR-2.2 (Local mode), RUL-4.       *)
(* - A person answers truly, unless Limits says otherwise. Who starts a     *)
(*   Ledger knows that none gave numbers and that no clone holds a lost     *)
(*   one. Who puts one back knows that no clone saw a later number. Who     *)
(*   resets a deleted one chooses a floor that is not below a number that   *)
(*   was given, or that a clone saw. A grant that nobody reported or saw is *)
(*   known to nobody. ADR-2.2                                               *)
(*   (No Ledger starts without a person's word, A Ledger is put back on the *)
(*   same word).                                                            *)
(* - A number stands on the Default branch in two documents only where one  *)
(*   was written by hand and landed past the gate: ADR-2.2 (Who is refused  *)
(*   though nothing was lost).                                              *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code. Tests do that.                                               *)
(* - Anything larger than the limits of the .cfg files.                     *)
(* - That a mint ends: how many times it tries (RUL-201), who waits (RUL-19)*)
(*   and whether a clone starves. Here a mint may give up at any moment.    *)
(* - Which document a draft is, and the place it holds: see                 *)
(*   ../number-drafts. Local mode, forks and mirrors: ../number-homes.      *)
(* - How a purge and a clear are pressed, their lines, the witness and the  *)
(*   Horizon. Here an ending is one step that deletes the Ledger and leaves *)
(*   one counter, called the floor. The model NumberEndings, on the branch  *)
(*   epic/proof--model-numbers, checks those.                               *)
(* - Several registries: one push for several, and the rule that one        *)
(*   regressed Ledger stops every write. No number depends on it here.      *)
(* - The reset ref beside the Ledger ref (ADR-13.2): both land, or neither. *)
(* - The second push of a write that the remote refused (AC-520).           *)
(* - What a clone reads when it grants nothing.                             *)
(* - Unless FirstOwn is TRUE, that a mint pushes first only where its clone *)
(*   wrote the last two commits. A mint may then always push first, which   *)
(*   allows more orders than the design does.                               *)
(*                                                                          *)
(* HOW TO RUN IT, and what each kind of .cfg file means: ../README.md.      *)
(* HOW TO READ THE REST. The last block of the first page of                *)
(* ../kept-answer/KeptAnswer.tla explains the signs.                        *)
EXTENDS Naturals, FiniteSets, Sequences, TLC

CONSTANTS Clones,       \* the clones, each with one engine
          Shared,       \* stands for "any clone": a draft is on a branch, and any clone may validate it
          Hand,         \* stands for a person who writes a number in a file and lands it
          MaxAsks,      \* mints that one clone asks for
          MaxDrafts,    \* drafts on the shared branch
          MaxHand,      \* documents numbered by hand
          MaxCommits,   \* Ledger commits built in one history, the first one included
          MaxCrashes,
          MaxResets,
          MaxRewinds,   \* times the remote's Ledger is restored from an older copy
          MaxDeletes,   \* times the remote's Ledger is deleted by hand
          MaxEnds,      \* purges and clears
          MaxGone,      \* clones that are lost for good
          MayLose,      \* whether a push may arrive after its sender stopped waiting, or never
          MayLand,      \* whether documents land on the Default branch
          Started,      \* whether the Ledger is there at the beginning
          SlowWord,     \* whether the push that a word allowed takes its time
          FirstOwn,     \* whether a mint pushes first only on two commits of its own clone
          Quiet,        \* whether a purge or a clear comes only while no other act is under way
          Old,          \* the clones that run an older tessr
          Limits,       \* the limits of ADR-2.4 that may happen, see below
          Mend,         \* rules that no record holds, tried here
          Broken        \* "none", or the one rule taken away

ASSUME Limits \subseteq {"the older copy takes the Default branch back", "a clone behind puts a rewound Ledger back",
                         "a wrong word starts a Ledger", "a wrong word puts a Ledger back",
                         "a reset's number is too low", "the marks are rebuilt"}
ASSUME Mend \subseteq {"the read-back compares the floor", "the read-back compares the joined histories"}

(* A holder is a document that asks for a number: <<clone, k>> for a mint,  *)
(* <<Shared, k>> for a draft, <<Hand, k>> for a file numbered by hand.      *)
Mints == Clones \X (1..MaxAsks)
Drafts == {Shared} \X (1..MaxDrafts)

VARIABLES
  commits,   \* every Ledger commit built, in order, see below. A commit is named by its place, and 0 is no commit
  ref,       \* the commit the remote's ref names
  floor,     \* the greatest counter that a purge or a clear recorded
  held,      \* the commits the remote's ref named at some moment, or their ancestors
  wire,      \* the pushes on their way: <<sender, commit, the commit it expects there>>
  main,      \* the Default branch: pairs <<number, holder>>
  told,      \* the grants reported as won: pairs <<number, holder>>
  settled,   \* pairs <<clone, draft>>: this clone gave that draft its number
  at,        \* what each clone does and knows, see below
  left,      \* what may still go wrong: crash, reset, rewind, delete, end, gone
  slips      \* the promises that a step broke, and two facts that a promise asks for

(* A commit's fields. "gives" are the grants it makes, "map" the drafts the *)
(* chain has granted, "rows" the pairs of a number and the document tied to *)
(* it, "line" its ancestors and itself, "on" the commit it replaces.        *)
(*                                                                          *)
(* A clone's fields.                                                        *)
(*   pc      idle, ready (it fetched and checked), sent, won, planned and   *)
(*           resent (a reset), asked (a push that a word allowed), gone     *)
(*   base    the head it builds on                                          *)
(*   branch  the Default branch as its last fetch brought it                *)
(*   floor   the floor as its last fetch brought it                         *)
(*   mark    its High-water mark                                            *)
(*   knows   every grant it ever saw. No rule reads it: only Seen does      *)
(*   job     "mint", "sync" (a validation), "claim" or "relink"             *)
(*   batch   the holders this cycle serves                                  *)
(*   mine    the commit it pushed                                           *)
(*   won     the grants it will report                                      *)

vars == <<commits, ref, floor, held, wire, main, told, settled, at, left, slips>>

Max(S) == IF S = {} THEN 0 ELSE CHOOSE n \in S : \A m \in S : m <= n
Numbers(pairs) == {p[1] : p \in pairs}
Line(i) == IF i = 0 THEN {} ELSE commits[i].line
Count(i) == IF i = 0 THEN 0 ELSE commits[i].count
Map(i) == IF i = 0 THEN {} ELSE commits[i].map
Rows(i) == IF i = 0 THEN {} ELSE commits[i].rows
Granted(i) == UNION {commits[j].gives : j \in Line(i)}
Clash(pairs, b) == \E p \in pairs, q \in b : p[1] = q[1] /\ p[2] # q[2]      \* one number, two documents

Obeys(c, rule) == Broken # rule /\ c \notin Old

Calm == [pc |-> "idle", base |-> 0, branch |-> {}, floor |-> 0, mark |-> 0, knows |-> {}, job |-> "",
         batch |-> {}, mine |-> 0, won |-> {}]
Rest(c) == [Calm EXCEPT !.mark = at[c].mark, !.knows = at[c].knows, !.floor = at[c].floor]
Seen1(c) == [Rest(c) EXCEPT !.mark = ref, !.knows = @ \cup Granted(ref), !.floor = floor]    \* after a good fetch

Init ==
  /\ commits = IF Started THEN <<[kind |-> "first", on |-> 0, line |-> {1}, count |-> 0, gives |-> {}, map |-> {},
                                  rows |-> {}]>> ELSE <<>>
  /\ ref = IF Started THEN 1 ELSE 0
  /\ held = IF Started THEN {1} ELSE {}
  /\ floor = 0 /\ wire = {} /\ main = {} /\ told = {} /\ settled = {}
  /\ at = [c \in Clones |-> Calm]
  /\ left = [crash |-> MaxCrashes, reset |-> MaxResets, rewind |-> MaxRewinds, delete |-> MaxDeletes, end |-> MaxEnds,
             gone |-> MaxGone]
  /\ slips = {}

---------------------------------------------------------------------------
(* THE REMOTE. A push waits on the wire until the remote takes or refuses   *)
(* it. A push that never arrives is one that waits there for ever, and with *)
(* MayLose its sender goes on without it.                                   *)

Accepts(w) ==
  LET new == commits[w[2]] IN
  CASE Broken = "pushed by force" -> TRUE
    [] Broken = "a reset pushed by force" /\ new.kind = "reset" -> TRUE
    [] Broken = "a plain push" -> ref = 0 \/ ref \in new.line
    [] OTHER -> ref = w[3]

(* The commit a push expects is behind the head r, which only grows from    *)
(* now on: the push is refused whenever it arrives. It is taken off the     *)
(* wire at once, so that TLC has fewer orders to try. For the same reason a *)
(* push that has no hope when it is sent is left out: its read-back would   *)
(* bring what a fetch brings, and the clone may fetch instead.              *)
Hopeless(on, r) == /\ Broken = "none" /\ left.rewind = 0 /\ left.delete = 0 /\ left.end = 0
                   /\ on # r /\ on \in Line(r) \cup {0}

Deliver(w) ==
  /\ w \in wire
  /\ IF Accepts(w)
     THEN /\ ref' = w[2] /\ held' = held \cup commits[w[2]].line
          /\ wire' = {v \in wire \ {w} : ~Hopeless(v[3], w[2])}
          /\ slips' = IF ref = w[3] THEN slips ELSE slips \cup {"Exact"}
     ELSE wire' = wire \ {w} /\ UNCHANGED <<ref, held, slips>>
  /\ UNCHANGED <<commits, floor, main, told, settled, at, left>>

(* Somebody restores the remote from an older copy. The Default branch goes *)
(* back with it, or stays.                                                  *)
Rewind(i) ==
  /\ left.rewind > 0 /\ i \in held \ {ref}
  /\ left' = [left EXCEPT !.rewind = @ - 1]
  /\ ref' = i
  /\ main' = IF "the older copy takes the Default branch back" \in Limits
             THEN {p \in main : p[1] <= Count(i)} ELSE main
  /\ slips' = IF main' = main THEN slips ELSE slips \cup {"a landed document went back"}
  /\ UNCHANGED <<commits, floor, held, wire, told, settled, at>>

Delete ==
  /\ left.delete > 0 /\ ref # 0
  /\ left' = [left EXCEPT !.delete = @ - 1] /\ ref' = 0
  /\ UNCHANGED <<commits, floor, held, wire, main, told, settled, at, slips>>

(* A purge or a clear: the Ledger goes, and its counter stays.              *)
End(c) ==
  /\ left.end > 0 /\ ref # 0 /\ at[c].pc = "idle" /\ (Quiet => wire = {} /\ \A d \in Clones : at[d].pc = "idle")
  /\ left' = [left EXCEPT !.end = @ - 1]
  /\ ref' = 0 /\ floor' = Max({floor, Count(ref), Count(at[c].mark)}) /\ at' = [at EXCEPT ![c].floor = floor']
  /\ UNCHANGED <<commits, held, wire, main, told, settled, slips>>

(* A document lands under the number that was reported for it. The gate     *)
(* refuses a second document of that number.                                *)
Land(p) ==
  /\ MayLand /\ p \in told /\ p[1] \notin Numbers(main) /\ main' = main \cup {p}
  /\ UNCHANGED <<commits, ref, floor, held, wire, told, settled, at, left, slips>>

(* A person writes a number in a file, and lands it past the gate.          *)
WriteByHand(n) ==
  LET k == Cardinality({q \in main : q[2][1] = Hand}) + 1 IN
  /\ k <= MaxHand /\ ~\E q \in main : q[1] = n /\ q[2][1] = Hand
  /\ main' = main \cup {<<n, <<Hand, k>>>>}
  /\ UNCHANGED <<commits, ref, floor, held, wire, told, settled, at, left, slips>>

---------------------------------------------------------------------------
(* A MINT, AND A VALIDATION. Both fetch, build, push, read back and report. *)

(* Any request may have come, or not yet, when a cycle builds its commit:   *)
(* the cycle serves the first ones that wait, however many. Requests of one *)
(* clone differ by their number alone, so the smaller ones come first.      *)
Served(h) == \E p \in told : p[2] = h
Waiting(c, job) ==
  IF job = "mint" THEN {h \in Mints : h[1] = c /\ ~Served(h)}
                  ELSE {h \in Drafts : <<c, h>> \notin settled}
Asks(c) == Waiting(c, "mint") \cup Waiting(c, "sync")
Batches(c, job) ==
  {b \in SUBSET Waiting(c, job) : b # {} /\ \A h \in b, g \in Waiting(c, job) : g[2] < h[2] => g \in b}

(* What a clone does with the head it fetched: it refuses one that is not   *)
(* its mark or a descendant of it, unless a floor holds the mark's counter  *)
(* (ADR-13.2, A stale mark is judged by its counter).                       *)
Covered(m) == floor > 0 /\ Count(m) <= floor
InLine(c) == LET m == at[c].mark IN m \in Line(ref) \cup {0} \/ Covered(m) \/ Broken = "the mark is not checked"

(* A grant counts from the greatest counter on record.                      *)
Counter(i, f) == IF Broken = "a grant counts from its Ledger alone" THEN Count(i) ELSE Max({Count(i), f})

(* No number below one that landed above the counter.                       *)
LandedAbove(b, i, f) == Max(Numbers(b)) > Counter(i, f)
FetchCompares(c) == Obeys(c, "landed numbers are not read") /\ Broken # "the fetch is not compared"
BackCompares(c) == Obeys(c, "landed numbers are not read") /\ Broken # "the read-back is not compared"

Fetch(c) ==
  /\ at[c].pc = "idle" /\ ref # 0 /\ InLine(c)
  /\ \/ Asks(c) # {} /\ ~(FetchCompares(c) /\ LandedAbove(main, ref, floor))
     \/ \E q \in main : q[2][1] = Hand                            \* a file to claim, or to give its number
  /\ at' = [at EXCEPT ![c] = [Seen1(c) EXCEPT !.pc = "ready", !.base = ref, !.branch = main]]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left, slips>>

(* The numbers follow the counter, in the order of the requests. A draft    *)
(* that the map holds keeps its number, unless the Default branch states    *)
(* that number in another document.                                         *)
Place(h, batch) == Cardinality({g \in batch : g[2] <= h[2]})
Grants(batch, i, f) == {<<Counter(i, f) + Place(h, batch), h>> : h \in batch}
Stands(p, b) == ~Clash({p}, b) \/ Broken = "the map is read whatever landed"
Found(batch, i, b) == {p \in Map(i) : p[2] \in batch /\ Stands(p, b)}
New(batch, i, b) == IF Broken = "the map is not read" THEN batch
                    ELSE {h \in batch : ~\E p \in Found(batch, i, b) : p[2] = h}

(* The commit that a clone builds on i, and its push.                       *)
Add(c, i, job, batch, com) ==
  LET n == Len(commits) + 1 IN
  /\ n <= MaxCommits /\ ~Hopeless(i, ref)
  /\ commits' = Append(commits, [com EXCEPT !.line = @ \cup {n}])
  /\ wire' = wire \cup {<<c, n, i>>}
  /\ at' = [at EXCEPT ![c].pc = "sent", ![c].job = job, ![c].base = i, ![c].batch = batch, ![c].mine = n]
  /\ slips' = slips \cup (IF Clash(com.gives, at[c].knows) THEN {"Seen"} ELSE {})
  /\ UNCHANGED <<ref, floor, held, main, told, settled, left>>

Child(i, count, gives, map, rows) ==
  [kind |-> "act", on |-> i, line |-> Line(i), count |-> count, gives |-> gives, map |-> map, rows |-> rows]

Push(c, i, job, batch) ==
  LET new   == New(batch, i, at[c].branch)
      gives == Grants(new, i, at[c].floor)
  IN
  IF new = {}                                          \* every draft has its number: nothing to push
  THEN /\ at' = [at EXCEPT ![c].pc = "won", ![c].job = job, ![c].batch = batch, ![c].won = Found(batch, i, at[c].branch)]
       /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left, slips>>
  ELSE Add(c, i, job, batch, Child(i, Counter(i, at[c].floor) + Cardinality(new), gives,
           Map(i) \cup {p \in gives : p[2] \in Drafts}, Rows(i) \cup gives))

Send(c) ==
  /\ at[c].pc = "ready" /\ ~(FetchCompares(c) /\ LandedAbove(at[c].branch, at[c].base, at[c].floor))
  /\ \E job \in {"mint", "sync"} : \E b \in Batches(c, job) : Push(c, at[c].base, job, b)

(* A mint that pushes first builds on the head at its clone's mark. The     *)
(* second case is broken-first-behind-mark.cfg: git's own fetch left the    *)
(* clone's view behind its mark, and the mint builds on that view.          *)
ByOne(c, i) == i # 0 /\ commits[i].gives # {} /\ \A p \in commits[i].gives : p[2][1] = c
SendFirst(c) ==
  /\ at[c].pc = "idle"
  /\ LET i == IF Broken = "the first push is built behind the mark" THEN ref ELSE at[c].mark IN
     /\ i # 0 /\ (FirstOwn => ByOne(c, i) /\ ByOne(c, commits[i].on))
     /\ \E b \in Batches(c, "mint") : Push(c, i, "mint", b)

(* The number that landed goes only to the document that landed. A file     *)
(* numbered by hand above the counter is adopted at its number: the claim.  *)
(* Where the Ledger ties that number to a document that does not state it   *)
(* on the Default branch, a relink gives it to the one that does.           *)
Claim(c) ==
  LET b == at[c].branch   i == at[c].base   top == Max(Numbers(b)) IN
  /\ at[c].pc = "ready" /\ LandedAbove(b, i, at[c].floor)
  /\ \E q \in b : /\ q[1] = top /\ ~Clash({q}, b)
                  /\ Add(c, i, "claim", {}, Child(i, top, {q}, Map(i), Rows(i) \cup {q}))

Relink(c) ==
  LET b == at[c].branch   i == at[c].base IN
  /\ at[c].pc = "ready"
  /\ \E q \in b, p \in Rows(i) :
       /\ q[2][1] = Hand /\ p[1] = q[1] /\ p[2] # q[2]
       /\ p \notin b \/ Broken = "a relink takes a number that its document states"
       /\ Add(c, i, "relink", {}, Child(i, Count(i), {}, Map(i), (Rows(i) \ {p}) \cup {q}))

(* The read-back is a fetch. It checks the mark, moves it, and decides from *)
(* the ref alone whether the commit is in the Ledger.                       *)
IsIn(i) ==
  CASE Broken = "a win is the ref at the commit itself" -> ref = i
    [] Broken = "no nonce" -> \E j \in Line(ref) : commits[j].on = commits[i].on /\ commits[j].count = commits[i].count
    [] OTHER -> i \in Line(ref)
Arrived(c, i) == (~\E w \in wire : w[1] = c /\ w[2] = i) \/ MayLose
LateAsks(c) == {<<Count(at[c].mine) + 1, h>> : h \in Waiting(c, "mint") \ at[c].batch}

(* E-ALLOC-LANDED after the push: the number stays given in the Ledger, and *)
(* the act reports nothing.                                                 *)
TooLate(c, i) ==
  \/ BackCompares(c) /\ (LandedAbove(main, ref, floor) \/ Clash(commits[i].gives, main))
  \/ "the read-back compares the floor" \in Mend /\ \E p \in commits[i].gives : p[1] <= floor
  \/ "the read-back compares the joined histories" \in Mend /\ Clash(commits[i].gives, Granted(ref))

ReadBack(c) ==
  LET i == at[c].mine IN
  /\ at[c].pc = "sent" /\ Broken # "a push is a win"
  /\ Arrived(c, i)
  /\ at' = [at EXCEPT ![c] =
       CASE ref = 0 \/ ~InLine(c) -> Rest(c)                              \* E-ALLOC-REGRESSION
         [] IsIn(i) /\ (at[c].job = "relink" \/ TooLate(c, i)) -> Seen1(c)
         [] IsIn(i) -> [Seen1(c) EXCEPT !.pc = "won", !.job = at[c].job, !.batch = at[c].batch, !.branch = main, !.won =
              IF at[c].job = "sync" /\ Broken # "the map is not read" THEN Found(at[c].batch, i, main)
              ELSE commits[i].gives \cup (IF Broken = "a late request takes the grant" THEN LateAsks(c) ELSE {})]
         [] OTHER -> [Seen1(c) EXCEPT !.pc = "ready", !.base = ref, !.branch = main]]     \* lost: it tries again
  /\ slips' = IF ref # 0 /\ InLine(c) /\ ~IsIn(i) /\ i \in Line(ref) THEN slips \cup {"TrueLoss"} ELSE slips
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left>>

(* Only for broken-no-read-back.cfg: the push was sent, so it won.          *)
Assume(c) ==
  /\ Broken = "a push is a win" /\ at[c].pc = "sent"
  /\ at' = [at EXCEPT ![c].pc = "won", ![c].won = commits[at[c].mine].gives]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left, slips>>

Report(c) ==
  /\ at[c].pc = "won"
  /\ told' = told \cup at[c].won
  /\ settled' = settled \cup {<<c, h>> : h \in {g \in at[c].batch : g[1] = Shared}}
  /\ at' = [at EXCEPT ![c] = Rest(c)]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, left, slips>>

(* E-ALLOC-CONTENTION. The user may ask again.                              *)
GiveUp(c) ==
  /\ at[c].pc \in {"ready", "planned"} /\ at' = [at EXCEPT ![c] = Rest(c)]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left, slips>>

(* The engine dies. Its push may still be on the wire. The user asks again. *)
(* Between its fetch and its push, GiveUp has the same effect.              *)
Crash(c) ==
  /\ left.crash > 0 /\ at[c].pc \notin {"idle", "ready"} /\ left' = [left EXCEPT !.crash = @ - 1]
  /\ at' = [at EXCEPT ![c] = IF Broken = "a crash loses the mark" THEN [Rest(c) EXCEPT !.mark = 0] ELSE Rest(c)]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, slips>>

(* The clone is deleted, with its marks, or its machine is lost.            *)
Vanish(c) ==
  /\ left.gone > 0 /\ at[c].pc = "idle" /\ left' = [left EXCEPT !.gone = @ - 1]
  /\ at' = [at EXCEPT ![c] = [Calm EXCEPT !.pc = "gone"]]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, slips>>

---------------------------------------------------------------------------
(* A PERSON'S WORD. The remote holds no Ledger. Its push names no commit:   *)
(* it lands only where there is none. The command fetches before it asks.   *)

Given == told \cup UNION {at[c].won : c \in Clones}
Here == {d \in Clones : at[d].pc # "gone"}

WordPush(c, n) ==
  /\ IF SlowWord
     THEN /\ wire' = wire \cup {<<c, n, 0>>} /\ UNCHANGED <<ref, held>>
          /\ at' = [at EXCEPT ![c].pc = "asked", ![c].mine = n, ![c].floor = floor]
     ELSE ref' = n /\ held' = held \cup commits'[n].line /\ at' = [at EXCEPT ![c].floor = floor] /\ UNCHANGED wire
  /\ UNCHANGED <<floor, main, told, settled, left>>

WordReadBack(c) ==                                     \* another clone's Ledger does as well
  /\ at[c].pc = "asked" /\ Arrived(c, at[c].mine)
  /\ at' = [at EXCEPT ![c] = IF ref = 0 \/ ~InLine(c) THEN Rest(c) ELSE Seen1(c)]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left, slips>>

(* A clone that never saw a Ledger, or whose mark a floor covers, starts    *)
(* one. Where a number landed above the floor, nobody is asked, and no      *)
(* Ledger starts. Two clones that start one build the same commit.          *)
Start(c) ==
  LET shown == Max(Numbers(main)) > floor
      yes   == (\A p \in Given : p[1] <= floor) /\ \A d \in Here : at[d].mark = 0 \/ Covered(at[d].mark)
      f     == IF Broken = "a new Ledger does not read the floor" THEN 0 ELSE floor
      first == [kind |-> "first", on |-> 0, line |-> {}, count |-> Max(Numbers(main) \cup {f}), gives |-> {},
                map |-> {}, rows |-> main]
      same  == {i \in 1..Len(commits) : [commits[i] EXCEPT !.line = {}] = first}
      n     == IF same = {} THEN Len(commits) + 1 ELSE CHOOSE i \in same : TRUE
  IN
  /\ at[c].pc = "idle" /\ ref = 0 /\ Asks(c) # {} /\ n <= MaxCommits
  /\ at[c].mark = 0 \/ Covered(at[c].mark) \/ Broken = "the mark is not checked"
  /\ yes \/ ~Obeys(c, "nobody is asked") \/ "a wrong word starts a Ledger" \in Limits
  /\ shown => ~Obeys(c, "a landed number stops no start")
  /\ commits' = IF same = {} THEN Append(commits, [first EXCEPT !.line = {n}]) ELSE commits
  /\ slips' = IF yes \/ shown THEN slips ELSE slips \cup {"a wrong word, and nothing landed"}
  /\ WordPush(c, n)

(* What the question shows of a clone: the last number it saw given.        *)
SawUpTo(c) == IF Broken = "the put-back names the last row" THEN Max(Numbers(Granted(at[c].mark)))
                                                            ELSE Count(at[c].mark)
Newest(c) == \A d \in Here : SawUpTo(d) <= SawUpTo(c)

(* A Ledger that was deleted by hand is put back on a word, by the clone    *)
(* that saw the greatest number. The owner answers no where the clone that  *)
(* saw it is gone.                                                          *)
SomebodySaw == \E d \in Here : \A p \in Given : p[1] <= Count(at[d].mark)

PutBack(c) ==
  /\ at[c].pc = "idle" /\ ref = 0 /\ at[c].mark # 0 /\ ~Covered(at[c].mark)
  /\ (SomebodySaw /\ Newest(c)) \/ ~Obeys(c, "nobody is asked") \/ "a wrong word puts a Ledger back" \in Limits
  /\ UNCHANGED <<commits, slips>> /\ WordPush(c, at[c].mark)

(* After a purge or a clear, the push that undoes it asks nothing, in any   *)
(* clone that holds a head of that Ledger.                                  *)
Undo(c) ==
  /\ at[c].pc = "idle" /\ ref = 0 /\ at[c].mark # 0 /\ Covered(at[c].mark)
  /\ UNCHANGED <<commits, slips>> /\ WordPush(c, at[c].mark)

(* A Ledger that was rewound: the plain push that E-ALLOC-REGRESSION names. *)
PrintedPush(c) ==
  /\ at[c].pc = "idle" /\ ref # 0 /\ ref # at[c].mark /\ ref \in Line(at[c].mark)
  /\ Newest(c) \/ "a clone behind puts a rewound Ledger back" \in Limits
  /\ ref' = at[c].mark
  /\ UNCHANGED <<commits, floor, held, wire, main, told, settled, at, left, slips>>

(* The file of the marks does not read, and is rebuilt from the view: it    *)
(* takes what the remote serves.                                            *)
Rebuild(c) ==
  /\ "the marks are rebuilt" \in Limits /\ at[c].pc = "idle" /\ at[c].mark # ref /\ ref # 0
  /\ at' = [at EXCEPT ![c].mark = ref]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left, slips>>

---------------------------------------------------------------------------
(* A RESET joins the remote's head and the clone's last-seen head, counts   *)
(* from the greatest number either shows, or the Default branch shows, and  *)
(* releases some documents: they lose their number, and nobody gets it.     *)
(* Where the Ledger was deleted by hand, a person also gives a number that  *)
(* nothing given is above.                                                  *)
ResetPlan(c) ==
  /\ left.reset > 0 /\ at[c].pc = "idle"
  /\ ref # 0 \/ (at[c].mark # 0 /\ ~Covered(at[c].mark))
  /\ left' = [left EXCEPT !.reset = @ - 1]
  /\ at' = [at EXCEPT ![c].pc = "planned", ![c].base = ref, ![c].branch = main]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, slips>>

ResetPush(c, releases) ==
  LET i     == at[c].base
      m     == IF Broken = "a reset forgets the last-seen head" THEN 0 ELSE at[c].mark
      n     == Len(commits) + 1
      both  == Rows(i) \cup Rows(m)
      kept  == IF releases THEN {} ELSE {p \in both : ~Clash({p}, both)}
      typed == CASE i # 0 \/ Broken = "a reset of a deleted Ledger needs no number" -> 0
                 [] "a reset's number is too low" \in Limits -> Count(m) + 1
                 [] OTHER -> Max(Numbers(Given) \cup {Count(at[d].mark) : d \in Here})
  IN
  /\ at[c].pc = "planned" /\ n <= MaxCommits /\ ~Hopeless(i, ref)
  /\ commits' = Append(commits,
       [kind |-> "reset", on |-> i, line |-> Line(i) \cup Line(m) \cup {n},
        count |-> IF Broken = "a reset frees the numbers it releases" THEN Max(Numbers(kept))
                  ELSE Max({Count(i), Count(m), typed} \cup Numbers(at[c].branch)),
        gives |-> {}, map |-> IF Broken = "a reset drops the maps" THEN {} ELSE Map(i) \cup Map(m), rows |-> kept])
  /\ at' = [at EXCEPT ![c].pc = "resent", ![c].mine = n]
  /\ IF i = 0 /\ ~SlowWord                             \* a word allowed this one too
     THEN ref = 0 /\ ref' = n /\ held' = held \cup commits'[n].line /\ UNCHANGED wire
     ELSE wire' = wire \cup {<<c, n, i>>} /\ UNCHANGED <<ref, held>>
  /\ UNCHANGED <<floor, main, told, settled, left, slips>>

ResetReadBack(c) ==
  /\ at[c].pc = "resent" /\ Arrived(c, at[c].mine)
  /\ at' = [at EXCEPT ![c] = IF at[c].mine \in Line(ref) THEN Seen1(c) ELSE Rest(c)]
  /\ UNCHANGED <<commits, ref, floor, held, wire, main, told, settled, left, slips>>

---------------------------------------------------------------------------
(* ALL THE STEPS TOGETHER.                                                  *)

Clone(c) == \/ Fetch(c) \/ Send(c) \/ SendFirst(c) \/ Claim(c) \/ Relink(c)
            \/ ReadBack(c) \/ Assume(c) \/ Report(c) \/ GiveUp(c) \/ Crash(c) \/ Vanish(c)
            \/ Start(c) \/ PutBack(c) \/ Undo(c) \/ WordReadBack(c) \/ PrintedPush(c) \/ Rebuild(c)
            \/ ResetPlan(c) \/ (\E r \in BOOLEAN : ResetPush(c, r)) \/ ResetReadBack(c)
            \/ End(c)
Next == \/ \E w \in wire : Deliver(w)
        \/ \E i \in held : Rewind(i)
        \/ Delete
        \/ \E p \in told : Land(p)
        \/ \E n \in 1..MaxCommits : WriteByHand(n)
        \/ \E c \in Clones : Clone(c)

Spec == Init /\ [][Next]_vars

---------------------------------------------------------------------------
(* THE PROMISES of the first page, as TLC checks them.                      *)

AllGrants == told \cup UNION {commits[i].gives : i \in held}

Once == ~Clash(AllGrants, AllGrants)
Told == ~Clash(told, told)
ToldAfterLanding == "a landed document went back" \in slips => Told
Shown == "a wrong word, and nothing landed" \notin slips => Told
Reported == \A p \in told : \E i \in held : p \in commits[i].gives
Kept == \A p \in told : p \in Granted(ref)
OneEach(S) == \A p, q \in S : (p[2] = q[2] /\ p[2] \in Drafts) => p[1] = q[1]
DraftOnce == OneEach(AllGrants)
DraftTold == OneEach(told)
TrueLoss == "TrueLoss" \notin slips
Exact == "Exact" \notin slips
Seen == "Seen" \notin slips
SeenWon == \A c \in Clones : at[c].pc = "won" => ~Clash(at[c].won, at[c].knows)
Landed == \A c \in Clones : at[c].pc = "won" => ~Clash(at[c].won, at[c].branch)
LandedRow == \A p \in told \cap main : ~Clash({p}, Rows(ref))

(* Not promises: each must be violated, or the runs above prove nothing.    *)
NeverTwoClones == ~\E p, q \in told : p[2][1] # q[2][1]
NeverRelinked == ~\E i \in held : \E q \in commits[i].rows : q[2][1] = Hand /\ q \notin Granted(i)
NeverPassedOver == \A p \in told : \A i \in held : p \in commits[i].gives =>
                     p[1] <= Count(commits[i].on) + Cardinality(commits[i].gives)

(* Two clones differ by their name alone.                                   *)
Alike == Permutations(Clones)
===========================================================================
