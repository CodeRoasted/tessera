---------------------------- MODULE KeptAnswer ----------------------------
(* An answer from memory is never stale.                                   *)
(*                                                                         *)
(* WHAT IT MODELS. The engine answers three reads from a state it keeps in *)
(* memory, while anyone writes to the disk at any moment. The kernel       *)
(* queues an event for each write. This module is the protocol by which    *)
(* the engine proves the state at each question, or refreshes it first.    *)
(*                                                                         *)
(* WHAT IT PROVES, by the entry that states it:                            *)
(*   Fresh       ADR-15.2.1, "Fresh"                                       *)
(*   Coherent    ADR-15.2.1, "One state per answer"                        *)
(*   Real        ADR-15.2.1: an answer uses no value the disk never held   *)
(*   OneInstant  ADR-15.2.3: a state the proof accepts is the tree as it   *)
(*               stands                                                    *)
(*   Bounded     ADR-15.2.6: a question runs one refresh of its own        *)
(*   Answered    ADR-15.2.6: every question ends                           *)
(* The criterion that tests the code for the same is AC-draft-feeced-1.    *)
(*                                                                         *)
(* HOW TO READ IT. The disk's steps come first, then the proof, then a     *)
(* question, then a refresh, then the properties. Every step says what     *)
(* changes; UNCHANGED lists the rest.                                      *)
(*                                                                         *)
(* HOW TO RUN IT, with TLC, the TLA+ checker, in this folder:              *)
(*   java -jar tla2tools.jar -config pass-live-one.cfg KeptAnswer.tla      *)
(* Each pass-*.cfg must end with no error. Each broken-*.cfg takes one     *)
(* rule out and must end in a violation. The first line of each file says  *)
(* which, and a passing one says how many distinct states TLC finds.       *)
(* TLC 1.7.4 can miss a violation (tlaplus/tlaplus issue 1515), so run a   *)
(* changed model on a 1.8.0 build too. The two must agree.                 *)
(*                                                                         *)
(* WHAT IT LEAVES OUT: the parser and the narrow refresh, the content of   *)
(* an answer, the proof by the key, the audit, and the bounds of time and  *)
(* memory.                                                                 *)
(*                                                                         *)
(* THE INPUTS, one of each kind that ADR-15.2.2 tells apart:               *)
(*   "a"  a file in the root directory "R", which always exists            *)
(*   "D"  the listing of a directory in R: it is made, filled, removed     *)
(*   "b"  a file in D: absent while D is                                   *)
(*   "c"  a file no watch covers (the user's git configuration): its       *)
(*        bytes are read at each question                                  *)
(* The value of an input is the number of writes made to it, so an old     *)
(* value is recognised as old.                                             *)
EXTENDS Naturals, FiniteSets

CONSTANTS Clients,      \* the clients that ask
          MaxWrites,    \* writes in one behaviour, of all inputs
          MaxAsks,      \* questions one client sends
          QueueCap,     \* events the kernel holds before it drops them
          MaxCrashes,   \* engine restarts
          MaxFails,     \* refreshes that end in an error
          Broken        \* "none", or the one rule taken out

Inputs == {"a", "D", "b", "c"}
ByEvent == {"a", "D", "b"}
Dirs == {"R", "D"}
Runs == Clients \cup {"early"}     \* who refreshes: a question, or the engine, early
All == ByEvent                     \* "everything changed": what an overflow says

VARIABLES
  disk,      \* the value of each input
  exists,    \* whether D exists
  inflight,  \* inputs whose new bytes can be read and whose writer's call has not returned
  returned,  \* the value of each input as of the last write that returned
  writes,    \* writes made so far
  queue,     \* changed inputs the kernel has queued
  lost,      \* the kernel dropped events and says so
  watching,  \* directories the kernel watches for this engine
  epoch,     \* drains that found events since the engine started
  moved,     \* for each input, the epoch of its last event
  kept,      \* the kept state: [ok, epoch, val, dir]
  run,       \* the one refresh in flight: [by, pc, epoch, val, dir, todo]
  ask,       \* each client's question: [pc, floor, held, got, n, own]; held is the version it took
  crashes, fails

vars == <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, ask, crashes, fails>>

Zero == [i \in Inputs |-> 0]
NoState == [ok |-> FALSE, epoch |-> 0, val |-> Zero, dir |-> FALSE]
NoRun == [by |-> "none", pc |-> "off", epoch |-> 0, val |-> Zero, dir |-> FALSE, todo |-> {}]
Quiet == [pc |-> "idle", floor |-> Zero, held |-> Zero, got |-> Zero, n |-> 0, own |-> 0]

Init ==
  /\ disk = Zero /\ exists = FALSE /\ inflight = {} /\ returned = Zero /\ writes = 0
  /\ queue = {} /\ lost = FALSE /\ watching = {"R"} /\ epoch = 0 /\ moved = Zero
  /\ kept = NoState /\ run = NoRun /\ ask = [c \in Clients |-> Quiet]
  /\ crashes = 0 /\ fails = 0

---------------------------------------------------------------------------
(* The disk. A write has two instants: its bytes can be read, then its     *)
(* event is queued and the writer's call returns.                          *)

Covered(i) == CASE i = "a" -> "R" \in watching /\ Broken # "a write no event tells"
                [] i = "D" -> "R" \in watching
                [] i = "b" -> "D" \in watching
                [] OTHER   -> FALSE

Notify(S) ==   \* the events of the inputs S reach the queue, or are dropped
  LET told == {i \in S : Covered(i)} IN
  IF Cardinality(queue \cup told) <= QueueCap
  THEN queue' = queue \cup told /\ lost' = lost
  ELSE queue' = queue /\ lost' = TRUE

EarlyEvent == Broken = "event before the bytes"

WriteFile(i) ==
  /\ writes < MaxWrites /\ i \in {"a", "b", "c"} /\ i \notin inflight
  /\ i = "b" => exists
  /\ disk' = [disk EXCEPT ![i] = @ + 1]
  /\ inflight' = inflight \cup {i} /\ writes' = writes + 1
  /\ UNCHANGED <<exists, returned, queue, lost, watching, epoch, moved, kept, run, ask, crashes, fails>>

Return(i) ==
  /\ i \in inflight
  /\ inflight' = inflight \ {i} /\ returned' = [returned EXCEPT ![i] = disk[i]]
  /\ Notify({i})
  /\ UNCHANGED <<disk, exists, writes, watching, epoch, moved, kept, run, ask, crashes, fails>>

(* A platform whose event comes first: the event, then the bytes.          *)
EventFirst(i) ==
  /\ EarlyEvent /\ writes < MaxWrites /\ i \in {"a"} /\ i \notin inflight
  /\ inflight' = inflight \cup {i} /\ writes' = writes + 1 /\ Notify({i})
  /\ UNCHANGED <<disk, exists, returned, watching, epoch, moved, kept, run, ask, crashes, fails>>
BytesLast(i) ==
  /\ EarlyEvent /\ i \in inflight
  /\ disk' = [disk EXCEPT ![i] = @ + 1] /\ inflight' = inflight \ {i}
  /\ returned' = [returned EXCEPT ![i] = disk[i] + 1]
  /\ UNCHANGED <<exists, writes, queue, lost, watching, epoch, moved, kept, run, ask, crashes, fails>>

(* D is made empty, moved in already holding b, or removed with b. The     *)
(* kernel's watch on D ends with D.                                        *)
MakeDir(filled) ==
  /\ writes < MaxWrites /\ ~exists /\ inflight \cap {"b"} = {}
  /\ exists' = TRUE /\ writes' = writes + 1
  /\ disk' = [disk EXCEPT !["D"] = @ + 1, !["b"] = IF filled THEN @ + 1 ELSE @]
  /\ returned' = [returned EXCEPT !["D"] = disk["D"] + 1, !["b"] = IF filled THEN disk["b"] + 1 ELSE @]
  /\ Notify({"D"})
  /\ UNCHANGED <<inflight, watching, epoch, moved, kept, run, ask, crashes, fails>>

RemoveDir ==
  /\ writes < MaxWrites /\ exists /\ inflight \cap {"b"} = {}
  /\ exists' = FALSE /\ writes' = writes + 1
  /\ disk' = [disk EXCEPT !["D"] = @ + 1, !["b"] = @ + 1]
  /\ returned' = [returned EXCEPT !["D"] = disk["D"] + 1, !["b"] = disk["b"] + 1]
  /\ Notify({"D"}) /\ watching' = watching \ {"D"}
  /\ UNCHANGED <<inflight, epoch, moved, kept, run, ask, crashes, fails>>

---------------------------------------------------------------------------
(* The drain: the engine reads every queued event under its short lock.    *)
(* An event is recorded against the epoch it was read in and is never      *)
(* unmarked; an overflow marks every watched input.                        *)

News == queue \cup (IF lost /\ Broken # "overflow ignored" THEN All ELSE {})
EpochAfter == IF News = {} THEN epoch ELSE epoch + 1
MovedAfter == [i \in Inputs |-> IF i \in News THEN epoch + 1 ELSE moved[i]]
Drained == queue' = {} /\ lost' = FALSE /\ epoch' = EpochAfter /\ moved' = MovedAfter

(* The proof: after a drain, no input has an event later than the epoch    *)
(* the kept state's reading began at, and the bytes read now are its own.  *)
Proven ==
  /\ kept.ok
  /\ Broken # "no proof" => \A i \in ByEvent : MovedAfter[i] <= kept.epoch
  /\ Broken # "unwatched file not read" => kept.val["c"] = disk["c"]

---------------------------------------------------------------------------
(* A question.                                                             *)

Ask(c) ==
  /\ ask[c].pc = "idle" /\ ask[c].n < MaxAsks
  /\ ask' = [ask EXCEPT ![c] = [pc |-> "prove", floor |-> returned, held |-> Zero, got |-> Zero, n |-> @.n + 1, own |-> 0]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes, fails>>

Prove(c) ==
  /\ ask[c].pc = "prove" /\ Drained
  /\ ask' = [ask EXCEPT ![c].pc = IF Proven THEN "first" ELSE "need",
                        ![c].held = IF Proven THEN kept.val ELSE @]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, watching, kept, run, crashes, fails>>

(* No proof: the question starts the one refresh, or waits for the one in  *)
(* flight and proves again when it ends.                                   *)
Wait(c) ==
  /\ ask[c].pc = "need" /\ run.pc # "off"
  /\ ask' = [ask EXCEPT ![c].pc = "wait"]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes, fails>>
Woken(c) ==
  /\ ask[c].pc = "wait" /\ run.pc = "off"
  /\ ask' = [ask EXCEPT ![c].pc = IF Broken = "waiter does not prove" /\ kept.ok THEN "first" ELSE "prove",
                        ![c].held = kept.val]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes, fails>>

(* An answer reads its state in more than one step, while refreshes go on. *)
(* It reads the version it took; a published version never changes.        *)
Source(c) == IF Broken = "state changed in place" THEN kept.val ELSE ask[c].held
ReadFirst(c) ==
  /\ ask[c].pc = "first"
  /\ ask' = [ask EXCEPT ![c].pc = "second", ![c].got = [i \in Inputs |-> IF i \in {"a", "c"} THEN Source(c)[i] ELSE 0]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes, fails>>
ReadSecond(c) ==
  /\ ask[c].pc = "second"
  /\ ask' = [ask EXCEPT ![c].pc = "answered", ![c].got = [i \in Inputs |-> IF i \in {"a", "c"} THEN @[i] ELSE Source(c)[i]]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes, fails>>

---------------------------------------------------------------------------
(* A refresh, one at a time: drain, read what moved since the kept state,  *)
(* publish under the epoch its reading began at. A directory is watched    *)
(* before it is listed.                                                    *)

Begin(r) ==
  /\ run.pc = "off"
  /\ IF r \in Clients THEN ask[r].pc = "need"
     ELSE (queue # {} \/ lost) /\ kept.ok
  /\ Drained
  /\ LET stale == IF kept.ok THEN {i \in ByEvent : MovedAfter[i] > kept.epoch} ELSE ByEvent
         again == IF {"D"} \cap stale # {} THEN stale \cup {"b"} ELSE stale
     IN run' = [by |-> r, pc |-> "read", epoch |-> EpochAfter, val |-> kept.val, dir |-> kept.dir,
                todo |-> again \cup {"c"}]
  /\ kept' = IF Broken = "events forgotten by a failed refresh" THEN [kept EXCEPT !.epoch = EpochAfter] ELSE kept
  /\ ask' = IF r \in Clients THEN [ask EXCEPT ![r].pc = "run", ![r].own = @ + 1] ELSE ask
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, watching, crashes, fails>>

(* An early refresh gives way to questions, except to one that             *)
(* waits for it.                                                           *)
MayRun == run.by = "early" /\ Broken = "gives way to its own waiter" =>
            \A c \in Clients : ask[c].pc \in {"idle", "answered"}

ReadFile(i) ==
  /\ run.pc = "read" /\ MayRun /\ i \in run.todo /\ i \in {"a", "c"}
  /\ run' = [run EXCEPT !.todo = @ \ {i}, !.val[i] = disk[i]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes, fails>>

(* D's listing. In order: watch D, then list it, then read b.              *)
ListD ==
  /\ run.pc = "read" /\ MayRun /\ "D" \in run.todo
  /\ run' = [run EXCEPT !.todo = @ \ {"D"}, !.val["D"] = disk["D"], !.dir = exists]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes, fails>>
WatchD ==
  /\ run.pc = "read" /\ MayRun /\ "D" \notin run.todo /\ run.dir /\ exists /\ "D" \notin watching
  /\ Broken # "empty directory not watched" \/ disk["b"] # 0
  /\ Broken = "listed before it is watched" => "b" \notin run.todo
  /\ watching' = watching \cup {"D"}
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, epoch, moved, kept, run, ask, crashes, fails>>
ReadB ==
  /\ run.pc = "read" /\ MayRun /\ "b" \in run.todo /\ "D" \notin run.todo
  /\ Broken \notin {"listed before it is watched", "empty directory not watched"} => (run.dir /\ exists => "D" \in watching)
  /\ run' = [run EXCEPT !.todo = @ \ {"b"}, !.val["b"] = disk["b"]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes, fails>>

(* The run ends. Its state is kept under the epoch its reading began at,   *)
(* proven or not: a later event makes it unproven by itself. The question  *)
(* that ran it answers from it, since every input was read, or proven,     *)
(* after the question came.                                                *)
Publish ==
  /\ run.pc = "read" /\ MayRun /\ run.todo = {}
  /\ Broken = "listed before it is watched" => (run.dir /\ exists => "D" \in watching)
  /\ kept' = [ok |-> TRUE, val |-> run.val, dir |-> run.dir,
              epoch |-> IF Broken = "stamped when the reading ends" THEN epoch ELSE run.epoch]
  /\ ask' = IF run.by \in Clients
            THEN [ask EXCEPT ![run.by].pc = "first", ![run.by].held = run.val] ELSE ask
  /\ run' = NoRun
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, crashes, fails>>

Fail ==   \* an error inside a refresh: its question asks again, nothing else changes
  /\ run.pc = "read" /\ fails < MaxFails /\ fails' = fails + 1 /\ run' = NoRun
  /\ ask' = IF run.by \in Clients THEN [ask EXCEPT ![run.by].pc = "prove"] ELSE ask
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, crashes>>

(* The engine dies. Memory and watches are gone; a question in flight is   *)
(* sent again (ADR-3.3). R is watched again before anything is read.       *)
Crash ==
  /\ crashes < MaxCrashes /\ crashes' = crashes + 1
  /\ queue' = {} /\ lost' = FALSE /\ watching' = {"R"} /\ epoch' = 0 /\ moved' = Zero /\ run' = NoRun
  /\ kept' = IF Broken = "state survives a restart" THEN [kept EXCEPT !.epoch = 0] ELSE NoState
  /\ ask' = [c \in Clients |-> IF ask[c].pc \in {"idle", "answered"} THEN ask[c] ELSE [ask[c] EXCEPT !.pc = "prove"]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, fails>>

Reset(c) ==   \* the client reads its answer and may ask again
  /\ ask[c].pc = "answered"
  /\ ask' = [ask EXCEPT ![c] = [Quiet EXCEPT !.n = ask[c].n]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes, fails>>

---------------------------------------------------------------------------
Disk == \/ \E i \in Inputs : (IF EarlyEvent /\ i = "a" THEN EventFirst(i) \/ BytesLast(i) ELSE WriteFile(i) \/ Return(i))
        \/ \E f \in BOOLEAN : MakeDir(f)
        \/ RemoveDir
Refresh == (\E i \in Inputs : ReadFile(i)) \/ ListD \/ WatchD \/ ReadB \/ Publish
Engine == \/ \E c \in Clients : Prove(c) \/ Wait(c) \/ Woken(c) \/ ReadFirst(c) \/ ReadSecond(c)
          \/ \E r \in Runs : Begin(r)
          \/ Refresh
Next == Disk \/ Engine \/ Fail \/ Crash \/ \E c \in Clients : Ask(c) \/ Reset(c)

Spec == /\ Init /\ [][Next]_vars
        /\ WF_vars(Refresh)
        /\ \A c \in Clients : WF_vars(Prove(c)) /\ WF_vars(Wait(c)) /\ WF_vars(Woken(c)) /\ WF_vars(ReadFirst(c)) /\ WF_vars(ReadSecond(c)) /\ SF_vars(Begin(c))

---------------------------------------------------------------------------
(* FRESH: every input an answer used is at least as new as the last write  *)
(* of it that had returned when the question was sent.                     *)
Fresh == \A c \in Clients : ask[c].pc = "answered" =>
           \A i \in Inputs : ask[c].got[i] >= ask[c].floor[i]

(* REAL: an answer uses no value the disk has not held.                    *)
Real == \A c \in Clients : \A i \in Inputs : ask[c].got[i] <= disk[i]

(* ONE INSTANT: a state the proof accepts is the tree at that instant,     *)
(* save writes whose call has not returned.                                *)
OneInstant == Proven => \A i \in Inputs :
                kept.val[i] = disk[i] \/ (i \in inflight /\ kept.val[i] + 1 = disk[i])

(* COHERENT: an answer reads one version from its first step to its last.  *)
Coherent == \A c \in Clients : ask[c].pc = "answered" => ask[c].got = ask[c].held

(* BOUNDED: a question runs at most one refresh of its own, plus one for   *)
(* each error and each restart it met.                                     *)
Bounded == \A c \in Clients : ask[c].own <= 1 + fails + crashes

(* ANSWERED: every question ends.                                          *)
Answered == \A c \in Clients : ask[c].pc = "prove" ~> ask[c].pc = "answered"
===========================================================================
