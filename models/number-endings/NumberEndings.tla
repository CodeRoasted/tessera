--------------------------- MODULE NumberEndings ---------------------------
(* AFTER A LEDGER WAS ENDED, CAN AN OLD NUMBER BE GIVEN AGAIN?              *)
(*                                                                          *)
(* A Registry's numbers are granted by its Ledger, a chain of commits that  *)
(* one ref of the team's remote names. ADR-2.2 says how a clone adds a      *)
(* grant to it. A Ledger can also be ended. A purge (ADR-13.2, RUL-103)     *)
(* deletes it once its Registry is no longer declared, and leaves a floor:  *)
(* a counter that no later Ledger of the prefix may start below. A clear    *)
(* (ADR-13.2) deletes every Ledger and every floor, and leaves a witness    *)
(* with the same counters. A move of the Horizon (ADR-6.2, RUL-158) is the  *)
(* only act that frees the numbers again. A person who regrets a purge or a *)
(* clear can put the old Ledger back (ADR-34.2.6), and a reset (ADR-13.2)   *)
(* joins two histories into one.                                            *)
(*                                                                          *)
(* This file describes that life of a Ledger, with several clones, some of  *)
(* them behind, as a small machine: a few facts, and the steps that change  *)
(* them. A checker, TLC, takes the steps in every possible order and looks  *)
(* for an order that breaks a promise. If there is one, TLC prints it step  *)
(* by step.                                                                 *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - Closed. A number that a purge or a clear recorded is never granted to  *)
(*   another holder, unless the Horizon freed it.                           *)
(* - Once. A number is never granted to two holders, unless the Horizon     *)
(*   freed it between the two.                                              *)
(* - Reported. A mint that reports success was in the Ledger.               *)
(* - Kept. It still is, unless a purge or a clear ended that Ledger.        *)
(* - DraftOnce. A draft gets one number, whichever clone validates it, as   *)
(*   long as no purge and no clear ended the Ledger that gave the first     *)
(*   one.                                                                   *)
(* - Seen. A clone never grants a number that it saw granted to another     *)
(*   holder, unless the Horizon freed it. It saw what its High-water mark   *)
(*   reached, up to an ending that made it drop that mark. A Ledger put     *)
(*   back after that, and rewound before the clone reads it again, is new   *)
(*   to it (ADR-2.4). This one holds even when somebody rewinds or deletes  *)
(*   the ref by hand. The others do not (ADR-2.4), so a file with a rewind  *)
(*   checks Seen and Reported alone.                                        *)
(*                                                                          *)
(* THE EXCEPTIONS, and the record that states each one.                     *)
(* - The Horizon frees a number when it moves to the commit that the purge  *)
(*   or the clear read, or after it: ADR-6.2, ADR-13.4, RUL-158.            *)
(* - A purge deletes the Ledger's rows: ADR-13.4. The drafts' map goes with *)
(*   them. ADR-13.2 says so for a clear. NO RECORD SAYS IT for a purge: a   *)
(*   draft that still stands on a branch then gets a second number.         *)
(* - After a rewind made by hand, a clone that never saw the lost commits   *)
(*   repeats their numbers: ADR-2.4.                                        *)
(*                                                                          *)
(* THE GAPS. The design as built breaks these promises in eight ways. A gap *)
(* is open when its name is in Open. Every gap is closed here by a proposal *)
(* that no record holds. The design as built does not pass: a pass-*.cfg    *)
(* with Open = {} checks the design with the eight proposals, and pass-as-  *)
(* built.cfg passes with seven gaps open only because its bounds are too    *)
(* small to reach them. No record states a gap, but for "a purge covers a   *)
(* later mark", where two records disagree. Each trace-*.cfg opens one gap  *)
(* and ends in the promise that it breaks. The same bounds with the gap     *)
(* closed lie inside those of a pass-*.cfg. Every gap was shown with the    *)
(* real tessr of 2026-12-23, by the test named.                             *)
(* - "a put-back ignores the floor". The plan of a reset reads no floor. In *)
(*   a clone that is behind, it names the push of an old head, below the    *)
(*   floor. Closed: such a head is joined into a reset that counts from the *)
(*   floor. (tests/recovery/test_reset_floor.py)                            *)
(* - "a clear forgets the purges". A clear deletes the floors and with them *)
(*   the lines that name the purged Ledgers. A clone that is behind is then *)
(*   told to push such a Ledger back. Closed: the witness keeps those       *)
(*   lines. (tests/recovery/test_clear_numbers.py)                          *)
(* - "a button reads an old branch". A purge and a clear read the Default   *)
(*   branch as the clone last fetched it. They can end a Ledger that is     *)
(*   declared again, and note a commit that the Horizon has passed: the     *)
(*   counter they leave then holds nothing. Closed: they fetch the Default  *)
(*   branch first. (test_purge_numbers.py, test_clear_numbers.py)           *)
(* - "the Horizon overtakes a button". The same, when the Horizon moves     *)
(*   while the push of the button is on its way. Closed: the push does not  *)
(*   land then. (test_purge_numbers.py)                                     *)
(* - "a first push arrives late". The push that starts a Ledger expects no  *)
(*   ref. It lands after that Ledger was used and purged, and starts again  *)
(*   from its old counter. Closed: it lands only beside the floor and the   *)
(*   witness that its sender read.                                          *)
(*   (tests/registries/test_allocator_late_start.py)                        *)
(* - "publishing leaves the floors". A floor or a witness written in Local  *)
(*   mode is not published with the ledgers. Closed: it is.                 *)
(*   (tests/registries/test_converge_publish_floor.py)                      *)
(* - "a purge covers a later mark". The line of a purge drops any mark of   *)
(*   the same Registry with a counter as low, also the mark of a Ledger     *)
(*   that began, or was put back, after that purge. The clone then accepts  *)
(*   a rewind that it should refuse. TWO RECORDS DISAGREE: rule 1 of a      *)
(*   stale mark, in ADR-13.2, orders the drop, and ADR-2.4 promises the     *)
(*   refusal. Closed: a mark remembers the lines it was taken beside, and   *)
(*   these never drop it. No line drops a mark while the remote holds an    *)
(*   ancestor of its head. (test_purge_numbers.py)                          *)
(* - "a clear drops the mark". The clone's part of a clear deletes every    *)
(*   mark, as ADR-13.2 says, also one that the witness does not cover. The  *)
(*   defect is that the plan of that clear prints "PLN-2 pending" and "the  *)
(*   number stays taken", and the next mint grants PLN-2. Closed: it keeps  *)
(*   that mark. (test_clear_numbers.py)                                     *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED, and the record that states it.                *)
(* - The remote takes one push whole or not at all, and changes a ref only  *)
(*   from the value that the push names: ADR-2.2, ADR-13.2.                 *)
(* - A push can arrive late, or never, and its sender cannot tell. ADR-2.2  *)
(*   says only that the read-back decides. NO RECORD SAYS that a push can   *)
(*   land after the read-back that looked for it.                           *)
(* - One fetch reads the Ledger, the floor and the witness at one moment:   *)
(*   ADR-2.2 (the four lines are always fetched together).                  *)
(* - The first commit of a Ledger is the same object in every clone, and    *)
(*   any other one is new: ADR-2.2.                                         *)
(* - A crash does not lose the High-water mark. NO RECORD SAYS that the     *)
(*   mark is on the disk before the mint answers.                           *)
(* - The commit of a reset carries the drafts' map of all that it joins.    *)
(*   ADR-2.2 says it of every later commit. ADR-13.2 does not name the map. *)
(* - Nobody writes under refs/tessera/ by hand but in the step Rewind:      *)
(*   ADR-13.4.                                                              *)
(* - A person may run a put-back that an older plan printed, and it is a    *)
(*   plain push: ADR-34.2.6.                                                *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code. Tests do that.                                               *)
(* - Anything larger than the limits of the .cfg files.                     *)
(* - What the files of the Default branch add. A Ledger that starts also    *)
(*   counts the numbers that the history states (ADR-5.2), and a clone      *)
(*   refuses to start one where the history shows lost numbers              *)
(*   (E-ALLOC-ABSENT, ADR-2.2). Here no document ever lands, so these       *)
(*   guards never help: this is the worst case.                             *)
(* - The step Raise, a purge that raises a floor. No file has the bounds    *)
(*   that reach it: it needs a rewind, two buttons and three mints. The     *)
(*   other steps are all taken in the pass-*.cfg files.                     *)
(* - Whether a refused clone finds its way out. Only a number granted       *)
(*   twice, or lost, is a fault here.                                       *)
(* - Several registries in one push, two prefixes, the names of the Global  *)
(*   registry, retirement and restore, two clones that both began in Local  *)
(*   mode, forks, the reset refs, and the stamp of the Horizon on a Ledger. *)
(*                                                                          *)
(* THE COMMITS. A Ledger commit has these fields: id, its name; anc, the    *)
(* names of its ancestors and its own; cnt, the counter; rows, the pairs of *)
(* a number and its holder that it records; by, the clone that wrote it,    *)
(* and twice, whether that clone wrote its parent too. The holder of a mint *)
(* is the name of the commit that grants it. The holder of a draft is a     *)
(* number above 100. A commit of the Default branch is its place in the     *)
(* order, and "now" is the last one. A floor has a name k and lines. A line *)
(* has the name k of the purge, the old head, the counter cnt, and p, the   *)
(* commit of the Default branch that the purge read. A witness has k, cnt,  *)
(* p, and olds, the heads it deleted.                                       *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from a release of            *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-purge.cfg NumberEndings.tla       *)
(* The first lines of each .cfg file say what to expect and what it         *)
(* tries. A pass-*.cfg must end with "No error has been found". A           *)
(* broken-*.cfg takes one rule away, and a trace-*.cfg opens one gap: each  *)
(* must end in the violation that it names. TLC 1.7.4 can miss a fault      *)
(* (tlaplus/tlaplus issue 1515), so run a changed model on a 1.8.0 build    *)
(* too. The two must agree. On a busy computer with one worker, the longest *)
(* run took 11 minutes (pass-purge), and most take under one.               *)
(*                                                                          *)
(* HOW TO READ THE REST. The last block of the first page of                *)
(* ../kept-answer/KeptAnswer.tla explains the signs. (e) = TRUE makes TLC   *)
(* read e as one value, and not as a choice of steps.                       *)
EXTENDS Naturals, FiniteSets, TLC

CONSTANTS Clones,       \* the clones, each with one engine
          Drafts,       \* drafts on a shared branch: numbers above 100, any clone may validate one
          None,         \* no commit, no floor, no witness, no mark
          MaxMints,     \* grants asked for in one history, by all clones, validations included
          MaxButtons,   \* purges, raises of a floor and clears
          MaxResets,    \* resets and put-backs
          MaxLands,     \* commits that land on the Default branch
          MaxRewinds,   \* times somebody rewinds or deletes the Ledger's ref by hand
          MaxLate,      \* pushes that do not arrive at once: any step may come before them, or they never arrive
          MaxCrashes,   \* engines killed between a push and its read-back
          StartsLocal,  \* whether the history begins in Local mode, in one clone
          Open,         \* the gaps of the design left open, see GAPS
          Broken        \* "none", or the one rule taken away

VARIABLES
  rem,     \* what the remote holds under refs/tessera/: ref, floor, wit
  main,    \* the Default branch: decl, hor, now
  at,      \* each clone: main (its view of the Default branch), mark (its High-water mark), held (the commits it
           \* holds), saw (the grants it saw), op (the grant it waits for)
  wire,    \* the pushes on their way
  late,    \* how many pushes did not arrive at once
  grants,  \* every grant the Ledger's ref ever held: n, h, e
  told,    \* the grants reported as won: pairs <<n, h>>
  past,    \* the commits the ref held, for a rewind to name one
  made,    \* commits built so far: the next one's name
  left,    \* what may still happen
  home     \* the one clone that holds the ledgers in Local mode, or None in Remote mode

vars == <<rem, main, at, wire, late, grants, told, past, made, left, home>>

Gaps == {"a purge covers a later mark", "a put-back ignores the floor", "a clear forgets the purges",
         "a button reads an old branch", "a first push arrives late", "a clear drops the mark",
         "publishing leaves the floors", "the Horizon overtakes a button"}
ASSUME Open \subseteq Gaps
Mended(g) == g \notin Open

Free == 99     \* the end of a grant whose number the Horizon freed

Max(S) == CHOOSE x \in S : \A y \in S : y <= x

---------------------------------------------------------------------------
(* WHAT A CLONE READS.                                                      *)

(* A line counts while the commit its purge read is not at or behind the    *)
(* Horizon: ADR-6.2.                                                        *)
Ahead(p, m) == IF Broken = "any horizon frees every floor" THEN m.hor = 0 ELSE p > m.hor

FloorAt(f, m) == IF f = None THEN 0 ELSE Max({0} \cup {l.cnt : l \in {x \in f.lines : Ahead(x.p, m)}})
WitAt(w, m) == IF w = None \/ ~Ahead(w.p, m) THEN 0 ELSE w.cnt
Taken(m) == Max({IF Broken = "a new Ledger does not read the floor" THEN 0 ELSE FloorAt(rem.floor, m),
                 IF Broken = "a new Ledger does not read the witness" THEN 0 ELSE WitAt(rem.wit, m)})

FloorName(f) == IF f = None THEN 0 ELSE f.k
WitName(w) == IF w = None THEN 0 ELSE w.k

(* The endings a clone has read of when it takes a mark. The design keeps   *)
(* none of this: it is the mend of one gap.                                 *)
Known == IF ~Mended("a purge covers a later mark") THEN {}
         ELSE (IF rem.floor = None THEN {} ELSE {l.k : l \in rem.floor.lines})
              \cup (IF rem.wit = None THEN {} ELSE {rem.wit.k} \cup {o.k : o \in rem.wit.olds})

Lines == IF rem.floor = None THEN {} ELSE rem.floor.lines
Olds == IF rem.wit = None THEN {} ELSE rem.wit.olds
Enough(a, b) == Broken = "a purge covers any mark" \/ a <= b

(* ADR-13.2, A stale mark is judged by its counter: rules 1 and 2.          *)
Rewound(m) == rem.ref # None /\ rem.ref.id \in m.led.anc
Covered(m) ==
  /\ Mended("a purge covers a later mark") => ~Rewound(m)
  /\ \/ \E l \in Lines : l.k \notin m.kn /\ Enough(m.led.cnt, l.cnt)
     \/ \E o \in Olds : o.k \notin m.kn /\ m.led.id \in o.old.anc
     \/ Olds # {} /\ rem.wit.k \notin m.kn /\ Enough(m.led.cnt, rem.wit.cnt)

Straight(m) == m = None \/ (rem.ref # None /\ m.led.id \in rem.ref.anc)
Accepts(c) == (\/ Straight(at[c].mark) \/ Covered(at[c].mark)
               \/ Broken = "the mark is not checked") = TRUE     \* "= TRUE" makes TLC read it as one value

(* Only the newest commits: a clone holds the ancestors of what it holds.   *)
Newest(S) == {x \in S : ~\E y \in S : y # x /\ x.id \in y.anc}
With(c, S) == Newest(at[c].held \cup (S \ {None}))
Holds(c, x) == \E y \in at[c].held : x.id \in y.anc

(* The grants that a clone saw: those of the heads it took as its mark. The *)
(* plan of a button reads a head too, but a plan moves no mark (ADR-2.2).   *)
(* A clone that drops its mark forgets the grants that were ended: from     *)
(* then on their numbers are in the keeping of the floor or the witness.    *)
Standing(saw, all) == {r \in saw : \E g \in all : <<g.n, g.h>> = r /\ g.e = 0}
Saw(c) == IF ~Accepts(c) THEN at[c].saw
          ELSE (IF Straight(at[c].mark) THEN at[c].saw ELSE Standing(at[c].saw, grants))
               \cup (IF rem.ref = None THEN {} ELSE rem.ref.rows)

MarkNow == IF rem.ref = None THEN None ELSE [led |-> rem.ref, kn |-> Known]

---------------------------------------------------------------------------
(* THE GRANTS, as somebody who sees everything counts them. e is 0 while    *)
(* the grant stands. A purge or a clear that records its number sets e to   *)
(* the commit of the Default branch it read, and a Horizon moved to that    *)
(* commit or after it sets e to Free.                                       *)

Ended(p, cnt) == {IF g.e = 0 /\ g.n <= cnt THEN [g EXCEPT !.e = p] ELSE g : g \in grants}
Moved(p, cnt) == {IF g.e # Free /\ g.n <= cnt THEN [g EXCEPT !.e = p] ELSE g : g \in grants}
Back(rows) == {IF g.e # Free /\ <<g.n, g.h>> \in rows THEN [g EXCEPT !.e = 0] ELSE g : g \in grants}
Added(rows) == {[n |-> r[1], h |-> r[2], e |-> 0] : r \in {x \in rows : ~\E g \in grants : <<g.n, g.h>> = x}}

Init ==
  /\ rem = [ref |-> None, floor |-> None, wit |-> None]
  /\ main = [decl |-> TRUE, hor |-> 0, now |-> 1]
  /\ at = [c \in Clones |-> [main |-> main, mark |-> None, held |-> {}, saw |-> {}, op |-> None]]
  /\ wire = {} /\ late = 0 /\ grants = {} /\ told = {} /\ past = {} /\ made = 0
  /\ left = [mint |-> MaxMints, button |-> MaxButtons, reset |-> MaxResets, land |-> MaxLands,
             rewind |-> MaxRewinds, crash |-> MaxCrashes]
  /\ IF StartsLocal THEN home \in Clones ELSE home = None

Idle(c) == at[c].op = None /\ home \in {None, c}

(* Every push has these fields: t, what it is; who, its sender; com, the    *)
(* commit for the Ledger's ref; on, the commit it replaces; floor and wit,  *)
(* what it writes there; wasf and wasw, the names of the floor and of the   *)
(* witness that its sender read, and hor, the Horizon at that time. A push  *)
(* that is not slow is the next step.                                       *)
Send(t, who, com, on, floor, wit) ==
  \E slow \in BOOLEAN :
    /\ slow => late < MaxLate
    /\ late' = IF slow THEN late + 1 ELSE late
    /\ wire' = wire \cup {[t |-> t, who |-> who, com |-> com, on |-> on, floor |-> floor, wit |-> wit,
                           wasf |-> FloorName(rem.floor), wasw |-> WitName(rem.wit), hor |-> main.hor, slow |-> slow]}

---------------------------------------------------------------------------
(* WHAT A CLONE DOES.                                                       *)

(* git pull brings the Default branch. A fetch of Tessera's reads what is   *)
(* under refs/tessera/, checks the mark, and moves it or drops it.          *)
Pull(c) ==
  /\ Idle(c) /\ at[c].main # main /\ at' = [at EXCEPT ![c].main = main]
  /\ UNCHANGED <<late, rem, main, wire, grants, told, past, made, left, home>>
Look(c) ==
  /\ Idle(c)
  /\ at' = [at EXCEPT ![c].mark = IF Accepts(c) THEN MarkNow ELSE @,
                      ![c].held = With(c, {rem.ref}), ![c].saw = Saw(c)]
  /\ at' # at
  /\ UNCHANGED <<late, rem, main, wire, grants, told, past, made, left, home>>

(* Convergence creates the Ledger that the Default branch declares.         *)
Create(c) ==
  /\ Idle(c) /\ at[c].main.decl /\ Accepts(c) /\ rem.ref = None
  /\ LET cnt == Taken(at[c].main)
         id == 1000 + 10 * at[c].main.hor + cnt     \* two clones build the same first commit
     IN Send("start", c, [id |-> id, anc |-> {id}, cnt |-> cnt, rows |-> {}, by |-> None, twice |-> FALSE],
             None, None, None)
  /\ wire' # wire
  /\ at' = [at EXCEPT ![c].mark = None, ![c].saw = Saw(c)]
  /\ UNCHANGED <<rem, main, grants, told, past, made, left, home>>

Next1(c, head, h) ==
  [id |-> made + 1, anc |-> head.anc \cup {made + 1}, cnt |-> head.cnt + 1,
   rows |-> head.rows \cup {<<head.cnt + 1, h>>}, by |-> c, twice |-> head.by = c]

(* A mint of an own document (h is a new holder) or the validation of a     *)
(* draft. It builds on the head it fetched or, when this clone wrote the    *)
(* last two commits, on its mark with no fetch.                             *)
Grant(c, h, first) ==
  /\ Idle(c) /\ at[c].main.decl /\ left.mint > 0
  /\ LET head == IF first THEN at[c].mark.led ELSE rem.ref IN
     /\ IF first THEN at[c].mark # None /\ head.by = c /\ head.twice
                 ELSE rem.ref # None /\ Accepts(c)
     /\ Broken # "the map is not read" => ~\E r \in head.rows : r[2] = h
     /\ LET com == Next1(c, head, h) IN
        /\ Send("mint", c, com, head, None, None)
        /\ at' = [at EXCEPT ![c].op = [id |-> com.id, n |-> com.cnt, h |-> h],
                            ![c].mark = IF first THEN @ ELSE MarkNow,
                            ![c].held = IF first THEN @ ELSE With(c, {rem.ref}),
                            ![c].saw = IF first THEN @ ELSE Saw(c)]
  /\ made' = made + 1 /\ left' = [left EXCEPT !.mint = @ - 1]
  /\ UNCHANGED <<rem, main, grants, told, past, home>>

Mint(c) == \E first \in BOOLEAN : Grant(c, made + 1, first)
Validate(c) == \E d \in Drafts : Grant(c, d, FALSE)

(* The read-back is a fetch. It alone decides.                              *)
ReadBack(c) ==
  /\ at[c].op # None
  /\ LET won == \/ rem.ref # None /\ at[c].op.id \in rem.ref.anc
                \/ Broken = "the push decides"
     IN told' = IF Accepts(c) /\ won THEN told \cup {<<at[c].op.n, at[c].op.h>>} ELSE told
  /\ at' = [at EXCEPT ![c].op = None, ![c].mark = IF Accepts(c) THEN MarkNow ELSE @,
                      ![c].held = With(c, {rem.ref}), ![c].saw = Saw(c)]
  /\ UNCHANGED <<late, rem, main, wire, grants, past, made, left, home>>

Crash(c) ==
  /\ at[c].op # None /\ left.crash > 0
  /\ at' = [at EXCEPT ![c].op = None] /\ left' = [left EXCEPT !.crash = @ - 1]
  /\ UNCHANGED <<late, rem, main, wire, grants, told, past, made, home>>

---------------------------------------------------------------------------
(* THE RED BUTTONS.                                                         *)

(* The Default branch as the button reads it. The design takes the clone's  *)
(* view, which may be old.                                                  *)
Read(c) == IF Mended("a button reads an old branch") THEN main ELSE at[c].main

Press == left.button > 0 /\ left' = [left EXCEPT !.button = @ - 1] /\ made' = made + 1

CntOr0(m) == IF m = None \/ Broken = "a purge does not read the mark" THEN 0 ELSE m.led.cnt
Granted(c) == \/ rem.ref.rows # {} \/ Cardinality(rem.ref.anc) > 1
              \/ at[c].mark # None /\ at[c].mark.led # rem.ref

Purge(c) ==
  /\ Idle(c) /\ ~Read(c).decl /\ rem.ref # None /\ Press
  /\ LET cnt == Max({rem.ref.cnt, CntOr0(at[c].mark)})
         line == [k |-> made + 1, old |-> rem.ref, cnt |-> cnt, p |-> Read(c).now]
     IN Send("purge", c, None, rem.ref,
             IF Granted(c) /\ Broken # "a purge leaves no floor"
             THEN [k |-> made + 1, lines |-> Lines \cup {line}] ELSE None, None)
  /\ at' = [at EXCEPT ![c].held = With(c, {rem.ref})]
  /\ UNCHANGED <<rem, main, grants, told, past, home>>

(* A purge raises a floor its Registry's mark outruns: ADR-13.2.            *)
Raise(c) ==
  /\ Idle(c) /\ ~Read(c).decl /\ rem.ref = None /\ Lines # {} /\ at[c].mark # None
  /\ \A l \in Lines : l.cnt < at[c].mark.led.cnt
  /\ Press
  /\ LET line == [k |-> made + 1, old |-> at[c].mark.led, cnt |-> at[c].mark.led.cnt, p |-> Read(c).now]
     IN Send("raise", c, None, None, [k |-> made + 1, lines |-> Lines \cup {line}], None)
  /\ UNCHANGED <<rem, main, at, grants, told, past, home>>

(* The clear's second run: every ref goes, and the witness stays.           *)
Clear(c) ==
  /\ Idle(c) /\ ~Read(c).decl /\ (rem.ref # None \/ rem.floor # None) /\ Press
  /\ LET gave == rem.ref # None /\ Granted(c)
         new == Max({0} \cup (IF gave THEN {rem.ref.cnt, CntOr0(at[c].mark)} ELSE {}) \cup {l.cnt : l \in Lines})
         was == IF rem.wit = None THEN 0 ELSE rem.wit.cnt
     IN Send("clear", c, None, rem.ref, None,
             [k |-> made + 1,
              cnt |-> IF Broken = "a clear records no counter" THEN 0 ELSE Max({new, was}),
              p |-> IF new > 0 \/ rem.wit = None THEN Read(c).now ELSE rem.wit.p,
              olds |-> Olds \cup (IF rem.ref = None THEN {} ELSE {[k |-> made + 1, old |-> rem.ref]})
                            \cup (IF Mended("a clear forgets the purges")
                                  THEN {[k |-> l.k, old |-> l.old] : l \in Lines} ELSE {})])
  /\ at' = [at EXCEPT ![c].held = With(c, {rem.ref})]
  /\ UNCHANGED <<rem, main, grants, told, past, home>>

(* The clone's part of a clear, in a clone that did not press the button:   *)
(* its user runs the clear there, and the clone forgets its mark.           *)
Forget(c) ==
  /\ Idle(c) /\ ~at[c].main.decl /\ rem.wit # None /\ rem.ref = None /\ rem.floor = None
  /\ at[c].mark # None
  /\ Mended("a clear drops the mark") => Covered(at[c].mark)
  /\ at' = [at EXCEPT ![c].mark = None, ![c].saw = Standing(@, grants)]
  /\ UNCHANGED <<late, rem, main, wire, grants, told, past, made, left, home>>

(* An ended Ledger's head that this clone still holds: ADR-34.2.6.          *)
Kept1(c) == {x \in {l.old : l \in Lines} \cup {o.old : o \in Olds} : Holds(c, x)}
Low(x, c) == Mended("a put-back ignores the floor") /\ x.cnt < Taken(at[c].main)

(* The reset joins every history it is given. With one history and no       *)
(* Ledger on the remote, it prints a plain push that puts that one back.    *)
Reset(c) ==
  /\ Idle(c) /\ at[c].main.decl /\ left.reset > 0
  /\ \E inc \in {None} \cup Kept1(c) :
       LET all == ({rem.ref} \ {None}) \cup      \* the remote's head is a parent even when another one descends from it
                  {x \in Newest({rem.ref, inc, IF at[c].mark = None THEN None ELSE at[c].mark.led} \ {None}) :
                     rem.ref # None => x.id \notin rem.ref.anc}
           one == CHOOSE x \in all : TRUE
           cnt == Max({x.cnt : x \in all} \cup
                      (IF Mended("a put-back ignores the floor") THEN {Taken(at[c].main)} ELSE {}))
       IN /\ all # {}
          /\ IF Cardinality(all) = 1 /\ (rem.ref # None \/ ~Low(one, c))
             THEN rem.ref = None /\ Send("back", c, one, None, None, None) /\ made' = made
             ELSE /\ made' = made + 1
                  /\ Send("reset", c, [id |-> made + 1, anc |-> (UNION {x.anc : x \in all}) \cup {made + 1},
                                    cnt |-> IF Broken = "a reset counts from the remote's head" /\ rem.ref # None
                                            THEN rem.ref.cnt ELSE cnt,
                                    rows |-> UNION {x.rows : x \in all}, by |-> None, twice |-> FALSE],
                          rem.ref, None, None)
  /\ left' = [left EXCEPT !.reset = @ - 1]
  /\ at' = [at EXCEPT ![c].held = With(c, {rem.ref})]
  /\ UNCHANGED <<rem, main, grants, told, past, home>>

(* The plain push that E-ALLOC-REGRESSION names when no record says that    *)
(* the Ledger was ended, and the one that a confirmed clear prints.         *)
PutBack(c) ==
  /\ Idle(c) /\ left.reset > 0
  /\ \/ /\ at[c].mark # None /\ ~Accepts(c) /\ Lines = {} /\ Olds = {}
        /\ (rem.ref = None \/ rem.ref.id \in at[c].mark.led.anc) = TRUE
        /\ Send("back", c, at[c].mark.led, None, None, None)
     \/ \E o \in Olds : /\ Holds(c, o.old) /\ rem.ref = None /\ ~Low(o.old, c)
                        /\ Send("back", c, o.old, None, None, None)
  /\ left' = [left EXCEPT !.reset = @ - 1]
  /\ UNCHANGED <<rem, main, at, grants, told, past, made, home>>

---------------------------------------------------------------------------
(* THE REMOTE takes one push at a time, whole or not at all.                *)

Same(m) == m.wasf = FloorName(rem.floor) /\ m.wasw = WitName(rem.wit)
SameFloor(m) == rem.floor = None \/ m.wasf = rem.floor.k
InTime(m) == Mended("a first push arrives late") => Same(m)
Fresh(m) == Mended("the Horizon overtakes a button") /\ m.hor # main.hor =>
              \A p \in {l.p : l \in {x \in (IF m.floor = None THEN {} ELSE m.floor.lines) : x.k = m.floor.k}}
                       \cup (IF m.wit = None THEN {} ELSE {m.wit.p}) : p > main.hor

Takes(m) ==
  CASE m.t = "mint"  -> \/ rem.ref = m.on
                        \/ Broken = "a plain push" /\ (rem.ref = None \/ rem.ref.id \in m.com.anc)
    [] m.t = "start" -> rem.ref = None /\ InTime(m)
    [] m.t = "reset" -> \/ rem.ref = m.on /\ (m.on = None => InTime(m))
                        \/ Broken = "a reset is forced"
    [] m.t = "back"  -> (rem.ref = None \/ rem.ref.id \in m.com.anc) /\ InTime(m)
    [] m.t = "purge" -> (rem.ref = m.on \/ Broken = "a purge is not leased") /\ SameFloor(m) /\ Fresh(m)
    [] m.t = "raise" -> SameFloor(m) /\ Fresh(m)
    [] m.t = "clear" -> /\ m.on = None \/ rem.ref = m.on \/ Broken = "a clear is not leased"
                        /\ Same(m) /\ Fresh(m)

(* A clone whose purge or clear landed at once forgets its mark, unless it  *)
(* was killed before that. One whose push was late keeps it: it had other   *)
(* things to do by then, or a later fetch drops the mark.                   *)
Arrive(m) ==
  /\ wire' = wire \ {m}
  /\ IF ~Takes(m) THEN UNCHANGED <<rem, grants, past>>
     ELSE
     /\ rem' = CASE m.t \in {"mint", "start", "reset", "back"} -> [rem EXCEPT !.ref = m.com]
                 [] m.t = "purge" -> [rem EXCEPT !.ref = None, !.floor = IF m.floor = None THEN @ ELSE m.floor]
                 [] m.t = "raise" -> [rem EXCEPT !.floor = m.floor]
                 [] m.t = "clear" -> [ref |-> IF m.on = None THEN rem.ref ELSE None, floor |-> None, wit |-> m.wit]
     /\ grants' = CASE m.t \in {"mint", "start", "reset", "back"} -> Back(m.com.rows) \cup Added(m.com.rows)
                    [] m.t = "purge" /\ m.floor = None -> Ended(main.now, m.on.cnt)
                    [] m.t \in {"purge", "raise"} ->
                         LET l == CHOOSE x \in m.floor.lines : x.k = m.floor.k IN Ended(l.p, l.cnt)
                    [] m.t = "clear" -> Moved(m.wit.p, Max({m.wit.cnt, IF m.on = None THEN 0 ELSE m.on.cnt}))
     /\ past' = IF MaxRewinds > 0 THEN past \cup ({rem'.ref} \ {None}) ELSE past
  /\ \/ UNCHANGED at
     \/ /\ m.t \in {"purge", "clear"} /\ ~m.slow /\ Takes(m) = TRUE /\ at[m.who].mark # None
        /\ at' = [at EXCEPT ![m.who].mark = None, ![m.who].saw = Standing(@, grants')]
  /\ UNCHANGED <<late, main, told, made, left, home>>

---------------------------------------------------------------------------
(* THE TEAM. Its commits on the Default branch declare the Registry,        *)
(* withdraw it, or move the Horizon forward.                                *)

Declare ==
  /\ left.land > 0 /\ left' = [left EXCEPT !.land = @ - 1]
  /\ main' = [main EXCEPT !.decl = ~@, !.now = @ + 1]
  /\ UNCHANGED <<late, rem, at, wire, grants, told, past, made, home>>

MoveHorizon ==
  /\ left.land > 0 /\ left' = [left EXCEPT !.land = @ - 1]
  /\ \E s \in (main.hor + 1)..main.now :
       /\ main' = [main EXCEPT !.hor = s, !.now = @ + 1]
       /\ grants' = {IF g.e \in 1..s THEN [g EXCEPT !.e = Free] ELSE g : g \in grants}
  /\ UNCHANGED <<late, rem, at, wire, told, past, made, home>>

(* Somebody rewinds the ref, or deletes it, with git and by hand.           *)
Rewind ==
  /\ left.rewind > 0 /\ left' = [left EXCEPT !.rewind = @ - 1] /\ rem.ref # None
  /\ \E x \in {None} \cup {y \in past : y.id \in rem.ref.anc /\ y # rem.ref} : rem' = [rem EXCEPT !.ref = x]
  /\ UNCHANGED <<late, main, at, wire, grants, told, past, made, home>>

(* The team adds a remote, and the clone publishes its Ledger there.        *)
Publish ==
  /\ home # None /\ wire = {} /\ at[home].op = None /\ home' = None
  /\ rem' = IF Mended("publishing leaves the floors") THEN rem ELSE [rem EXCEPT !.floor = None, !.wit = None]
  /\ UNCHANGED <<late, main, at, wire, grants, told, past, made, left>>

Clone(c) == \/ Pull(c) \/ Look(c) \/ Create(c) \/ Mint(c) \/ Validate(c) \/ ReadBack(c) \/ Crash(c)
            \/ Purge(c) \/ Raise(c) \/ Clear(c) \/ Forget(c) \/ Reset(c) \/ PutBack(c)
Next == IF \E m \in wire : ~m.slow
        THEN \E m \in wire : ~m.slow /\ Arrive(m)
        ELSE \/ \E c \in Clones : Clone(c)
             \/ \E m \in wire : Arrive(m)
             \/ Declare \/ MoveHorizon \/ Rewind \/ Publish

Spec == Init /\ [][Next]_vars

---------------------------------------------------------------------------
(* THE PROMISES of the first page, as TLC checks them.                      *)

Twice(g, f) == g.n = f.n /\ g.h # f.h /\ g.e # Free /\ f.e # Free

Closed == \A g, f \in grants : Twice(g, f) => g.e = 0 /\ f.e = 0
Once == \A g, f \in grants : ~Twice(g, f)
Reported == \A t \in told : \E g \in grants : <<g.n, g.h>> = t
Kept == \A g \in grants : <<g.n, g.h>> \in told /\ g.e = 0 => rem.ref # None /\ <<g.n, g.h>> \in rem.ref.rows
DraftOnce == \A g, f \in grants : g.h \in Drafts /\ g.h = f.h /\ g.e = 0 /\ f.e = 0 => g.n = f.n
Seen == \A c \in Clones : at[c].op # None =>
          ~\E g \in grants : /\ g.n = at[c].op.n /\ g.h # at[c].op.h /\ g.e # Free
                             /\ <<g.n, g.h>> \in at[c].saw

Alike == Permutations(Clones)
=============================================================================
