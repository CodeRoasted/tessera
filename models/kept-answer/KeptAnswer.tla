---------------------------- MODULE KeptAnswer ----------------------------
(* An answer from memory is never stale.                                    *)
(*                                                                          *)
(* WHAT IT MODELS. The engine answers three reads from a state it keeps in  *)
(* memory, while anyone writes to the disk at any moment. The kernel        *)
(* queues an event for each write. This module is the protocol by which     *)
(* the engine proves the state at each question, or refreshes it first      *)
(* (ADR-15.2.1 and ADR-15.2.3). Each property, at the end of the file,      *)
(* names the entry that states it. AC-draft-feeced-1 tests the code for     *)
(* the same.                                                                *)
(*                                                                          *)
(* WHAT IT ASSUMES.                                                         *)
(* - The kernel queues a watched write's event after its bytes can be read  *)
(*   and before the writer's call returns. It says when it drops events.    *)
(* - A proof is one step. In the engine the queue is read first and the     *)
(*   unwatched files next, both after the question came, which is all that  *)
(*   Fresh needs.                                                           *)
(* - A step that stays possible is taken in the end (WF, at Spec). The      *)
(*   engine needs no more than that to end every question.                  *)
(*                                                                          *)
(* WHAT IT LEAVES OUT. The parser and the narrow refresh. The content of an *)
(* answer. The proof by the digest, the audit, and the bounds of time and   *)
(* memory. When an early refresh starts: here, at any moment after an event.*)
(* A write through a shared memory mapping, a mount, and a directory renamed*)
(* with its watch, which a refresh must watch again under its new name.     *)
(*                                                                          *)
(* HOW TO READ IT. x' is x after the step. /\ is and, \/ is or, ~ is not,   *)
(* => is implies. [f EXCEPT ![k] = v] is f with k set to v, and @ is the old*)
(* value. P ~> Q means that Q always follows P. UNCHANGED lists what a step *)
(* leaves alone. TLC tries every order of the steps, within the bounds of   *)
(* the configuration file. The disk's steps come first, then the proof, a   *)
(* question, a refresh, and the properties.                                 *)
(*                                                                          *)
(* HOW TO RUN IT. With Java, and tla2tools.jar from the release v1.7.4 of   *)
(* tlaplus/tlaplus on GitHub, in this folder:                               *)
(*   java -jar tla2tools.jar -config pass-live-one.cfg KeptAnswer.tla       *)
(* Each pass-*.cfg must end with no error. Each broken-*.cfg takes out one  *)
(* rule of the engine, or one promise of the kernel, and must end in a      *)
(* violation. The first line of each file says what to expect. "Safety"     *)
(* means that no bad state is reached, "liveness" that every question ends. *)
(* TLC 1.7.4 can miss a violation (tlaplus/tlaplus issue 1515), so run a    *)
(* changed model on a 1.8.0 build too. The two must agree.                  *)
(*                                                                          *)
(* THE INPUTS, one of each kind that ADR-15.2.2 tells apart:                *)
(*   "a"  a file in the root directory "R", which always exists             *)
(*   "D"  the listing of a directory in R: it is made, filled, removed      *)
(*   "b"  a file in D: absent while D is                                    *)
(*   "c"  a file that is not watched, whose bytes are read at each question *)
(* The value of an input is the number of writes made to it, so an old      *)
(* value is recognised as old.                                              *)
EXTENDS Naturals, FiniteSets

CONSTANTS Clients,      \* the clients that ask
          MaxWrites,    \* writes in one behaviour, of all inputs
          MaxAsks,      \* questions one client sends
          QueueCap,     \* events the kernel holds before it drops them
          MaxCrashes,   \* engine restarts
          MayFail,      \* whether a refresh, or a fresh read, may end in an error, any number of times
          Broken        \* "none", or the one rule or promise taken out

Inputs == {"a", "D", "b", "c"}
ByEvent == {"a", "D", "b"}         \* the watched inputs

VARIABLES
  disk,      \* the value of each input
  exists,    \* whether D exists
  inflight,  \* inputs whose new bytes can be read and whose writer's call has not returned
  returned,  \* the value of each input as of the last write that returned
  writes,    \* writes made so far
  queue,     \* changed inputs the kernel has queued
  lost,      \* the kernel dropped events and says so
  watching,  \* directories the kernel watches for this engine
  epoch,     \* readings of the queue that found events since the engine started
  moved,     \* for each input, the epoch of its last event
  kept,      \* the kept state: ok (there is one), epoch, val (its values), dir (whether D exists in it)
  run,       \* the one refresh under way: on, early, epoch, val, dir, todo (inputs to read), serves (see Begin)
  ask,       \* each client's question, see below
  crashes

(* A question's fields. pc is where it stands: idle, prove, then first,     *)
(* second, answered when the state is proved. Otherwise wait, and then      *)
(* first, or prove again, or alone, lists, first or refused after an error. *)
(* floor is the value each input had when the question was sent, held the   *)
(* state it took, got what the answer read, n the questions sent so far,    *)
(* waits the refreshes this question waited for.                            *)

vars == <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, ask, crashes>>

Zero == [i \in Inputs |-> 0]
NoState == [ok |-> FALSE, epoch |-> 0, val |-> Zero, dir |-> FALSE]
NoRun == [on |-> FALSE, early |-> FALSE, epoch |-> 0, val |-> Zero, dir |-> FALSE, todo |-> {}, serves |-> {}]
Quiet == [pc |-> "idle", floor |-> Zero, held |-> Zero, got |-> Zero, n |-> 0, waits |-> 0]
Ended == {"idle", "answered", "refused"}
OneMore(waits) == IF waits = 3 THEN 3 ELSE waits + 1     \* three is already too many, and TLC needs an end

Init ==
  /\ disk = Zero /\ exists = FALSE /\ inflight = {} /\ returned = Zero /\ writes = 0
  /\ queue = {} /\ lost = FALSE /\ watching = {"R"} /\ epoch = 0 /\ moved = Zero
  /\ kept = NoState /\ run = NoRun /\ ask = [c \in Clients |-> Quiet] /\ crashes = 0

---------------------------------------------------------------------------
(* The disk. A write has two instants: its bytes can be read, then its      *)
(* event is queued and the writer's call returns.                           *)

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
  /\ UNCHANGED <<exists, returned, queue, lost, watching, epoch, moved, kept, run, ask, crashes>>

Return(i) ==
  /\ i \in inflight
  /\ inflight' = inflight \ {i} /\ returned' = [returned EXCEPT ![i] = disk[i]]
  /\ Notify({i})
  /\ UNCHANGED <<disk, exists, writes, watching, epoch, moved, kept, run, ask, crashes>>

(* A platform whose event comes first: the event, then the bytes.           *)
EventFirst(i) ==
  /\ EarlyEvent /\ writes < MaxWrites /\ i \in {"a"} /\ i \notin inflight
  /\ inflight' = inflight \cup {i} /\ writes' = writes + 1 /\ Notify({i})
  /\ UNCHANGED <<disk, exists, returned, watching, epoch, moved, kept, run, ask, crashes>>
BytesLast(i) ==
  /\ EarlyEvent /\ i \in inflight
  /\ disk' = [disk EXCEPT ![i] = @ + 1] /\ inflight' = inflight \ {i}
  /\ returned' = [returned EXCEPT ![i] = disk[i] + 1]
  /\ UNCHANGED <<exists, writes, queue, lost, watching, epoch, moved, kept, run, ask, crashes>>

(* D is made empty, moved in already holding b, or removed with b. The      *)
(* kernel's watch on D ends with D.                                         *)
MakeDir(filled) ==
  /\ writes < MaxWrites /\ ~exists /\ inflight \cap {"b"} = {}
  /\ exists' = TRUE /\ writes' = writes + 1
  /\ disk' = [disk EXCEPT !["D"] = @ + 1, !["b"] = IF filled THEN @ + 1 ELSE @]
  /\ returned' = [returned EXCEPT !["D"] = disk["D"] + 1, !["b"] = IF filled THEN disk["b"] + 1 ELSE @]
  /\ Notify({"D"})
  /\ UNCHANGED <<inflight, watching, epoch, moved, kept, run, ask, crashes>>

RemoveDir ==
  /\ writes < MaxWrites /\ exists /\ inflight \cap {"b"} = {}
  /\ exists' = FALSE /\ writes' = writes + 1
  /\ disk' = [disk EXCEPT !["D"] = @ + 1, !["b"] = @ + 1]
  /\ returned' = [returned EXCEPT !["D"] = disk["D"] + 1, !["b"] = disk["b"] + 1]
  /\ Notify({"D"}) /\ watching' = watching \ {"D"}
  /\ UNCHANGED <<inflight, epoch, moved, kept, run, ask, crashes>>

---------------------------------------------------------------------------
(* The proof. The engine reads every queued event under its short lock. An  *)
(* event is recorded against the epoch it was read in and is never cleared. *)
(* Lost events mark every watched input.                                    *)

News == queue \cup (IF lost /\ Broken # "overflow ignored" THEN ByEvent ELSE {})
EpochAfter == IF News = {} THEN epoch ELSE epoch + 1
MovedAfter == [i \in Inputs |-> IF i \in News THEN epoch + 1 ELSE moved[i]]
Drained == queue' = {} /\ lost' = FALSE /\ epoch' = EpochAfter /\ moved' = MovedAfter

(* Accepted when no input has an event later than the epoch the kept        *)
(* state's reading began at, and the unwatched file still holds its bytes.  *)
Proven ==
  /\ kept.ok
  /\ Broken # "no proof" => \A i \in ByEvent : MovedAfter[i] <= kept.epoch
  /\ Broken # "unwatched file not read" => kept.val["c"] = disk["c"]

---------------------------------------------------------------------------
Ask(c) ==
  /\ ask[c].pc = "idle" /\ ask[c].n < MaxAsks
  /\ ask' = [ask EXCEPT ![c] = [Quiet EXCEPT !.pc = "prove", !.floor = returned, !.n = ask[c].n + 1]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

(* With no proof the question waits: for the refresh under way, or for the  *)
(* next one, which its waiting starts.                                      *)
Prove(c) ==
  /\ ask[c].pc = "prove" /\ Drained
  /\ ask' = [ask EXCEPT ![c].pc = IF Proven THEN "first" ELSE "wait",
                        ![c].held = IF Proven THEN kept.val ELSE @,
                        ![c].waits = IF ~Proven /\ run.on THEN OneMore(@) ELSE @]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, watching, kept, run, crashes>>

(* An answer reads its state in more than one step, while refreshes go on.  *)
(* It reads the state it took; a published state never changes.             *)
Source(c) == IF Broken = "state changed in place" THEN kept.val ELSE ask[c].held
ReadFirst(c) ==
  /\ ask[c].pc = "first"
  /\ ask' = [ask EXCEPT ![c].pc = "second", ![c].got = [i \in Inputs |-> IF i \in {"a", "c"} THEN Source(c)[i] ELSE 0]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>
ReadSecond(c) ==
  /\ ask[c].pc = "second"
  /\ ask' = [ask EXCEPT ![c].pc = "answered", ![c].got = [i \in Inputs |-> IF i \in {"a", "c"} THEN @[i] ELSE Source(c)[i]]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

(* After an error in the refresh it waited for, a question reads the disk   *)
(* for itself, as an engine that keeps no state, and ends with its answer   *)
(* or its refusal.                                                          *)
Alone(c) ==
  /\ \/ /\ ask[c].pc = "alone"
        /\ ask' = [ask EXCEPT ![c].pc = "lists", ![c].held = [@ EXCEPT !["a"] = disk["a"], !["c"] = disk["c"]]]
     \/ /\ ask[c].pc = "lists"
        /\ ask' = [ask EXCEPT ![c].pc = "first", ![c].held = [@ EXCEPT !["D"] = disk["D"], !["b"] = disk["b"]]]
     \/ /\ ask[c].pc \in {"alone", "lists"} /\ MayFail
        /\ ask' = [ask EXCEPT ![c].pc = "refused"]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

Reset(c) ==   \* the client reads its answer or its refusal and may ask again
  /\ ask[c].pc \in {"answered", "refused"}
  /\ ask' = [ask EXCEPT ![c] = [Quiet EXCEPT !.n = ask[c].n]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

---------------------------------------------------------------------------
(* A refresh, one at a time: read the queue, read what moved since the kept *)
(* state, publish under the epoch its reading began at. A question that     *)
(* waits starts it, or an event does, early. It serves every question that  *)
(* came before it began: each input is read, or proved unchanged, after     *)
(* that question was sent.                                                  *)

Waiting == {c \in Clients : ask[c].pc = "wait"}

Begin ==
  /\ ~run.on
  /\ Waiting # {} \/ (kept.ok /\ (queue # {} \/ lost))
  /\ Drained
  /\ LET stale == IF kept.ok THEN {i \in ByEvent : MovedAfter[i] > kept.epoch} ELSE ByEvent
         again == IF "D" \in stale THEN stale \cup {"b"} ELSE stale
     IN run' = [on |-> TRUE, early |-> Waiting = {}, epoch |-> EpochAfter, val |-> kept.val, dir |-> kept.dir,
                todo |-> again \cup {"c"}, serves |-> {c \in Clients : ask[c].pc \in {"prove", "wait"}}]
  /\ kept' = IF Broken = "events forgotten by a failed refresh" THEN [kept EXCEPT !.epoch = EpochAfter] ELSE kept
  /\ ask' = [c \in Clients |-> IF c \in Waiting THEN [ask[c] EXCEPT !.waits = OneMore(@)] ELSE ask[c]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, watching, crashes>>

ReadFile(i) ==
  /\ run.on /\ i \in run.todo /\ i \in {"a", "c"}
  /\ run' = [run EXCEPT !.todo = @ \ {i}, !.val[i] = disk[i]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes>>

(* A directory, in order: list R, watch D, then read what D holds.          *)
ListD ==
  /\ run.on /\ "D" \in run.todo
  /\ run' = [run EXCEPT !.todo = @ \ {"D"}, !.val["D"] = disk["D"], !.dir = exists]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes>>
WatchD ==
  /\ run.on /\ "D" \notin run.todo /\ run.dir /\ exists /\ "D" \notin watching
  /\ Broken # "empty directory not watched" \/ disk["b"] # 0
  /\ Broken = "listed before it is watched" => "b" \notin run.todo
  /\ watching' = watching \cup {"D"}
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, epoch, moved, kept, run, ask, crashes>>
ReadB ==
  /\ run.on /\ "b" \in run.todo /\ "D" \notin run.todo
  /\ Broken \notin {"listed before it is watched", "empty directory not watched"} => (run.dir /\ exists => "D" \in watching)
  /\ run' = [run EXCEPT !.todo = @ \ {"b"}, !.val["b"] = disk["b"]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes>>

(* The refresh ends. Its state is kept, proven or not: a later event makes  *)
(* it unproven by itself. The questions it serves take it. One that came    *)
(* after it began proves again.                                             *)
Publish ==
  /\ run.on /\ run.todo = {}
  /\ Broken = "listed before it is watched" => (run.dir /\ exists => "D" \in watching)
  /\ kept' = [ok |-> TRUE, val |-> run.val, dir |-> run.dir,
              epoch |-> IF Broken = "stamped when the reading ends" THEN epoch ELSE run.epoch]
  /\ LET takes == CASE Broken = "a late question takes the result" -> Waiting
                    [] Broken = "every question proves again" -> {}
                    [] OTHER -> Waiting \cap run.serves
     IN ask' = [c \in Clients |-> IF c \in takes THEN [ask[c] EXCEPT !.pc = "first", !.held = run.val]
                                 ELSE IF c \in Waiting THEN [ask[c] EXCEPT !.pc = "prove"] ELSE ask[c]]
  /\ run' = NoRun
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, crashes>>

Fail ==   \* an error inside the refresh: nothing is kept, and each question waiting for it reads alone
  /\ run.on /\ MayFail /\ run' = NoRun
  /\ ask' = [c \in Clients |-> IF c \notin Waiting THEN ask[c]
               ELSE [ask[c] EXCEPT !.pc = IF Broken = "a failed refresh is tried again" THEN "prove" ELSE "alone"]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, crashes>>

(* The engine dies. Memory and watches are gone, and a question under way is*)
(* sent again to the next engine (ADR-3.3), which counts its waits anew.    *)
Crash ==
  /\ crashes < MaxCrashes /\ crashes' = crashes + 1
  /\ queue' = {} /\ lost' = FALSE /\ watching' = {"R"} /\ epoch' = 0 /\ moved' = Zero /\ run' = NoRun
  /\ kept' = IF Broken = "state survives a restart" THEN [kept EXCEPT !.epoch = 0] ELSE NoState
  /\ ask' = [c \in Clients |-> IF ask[c].pc \in Ended THEN ask[c] ELSE [ask[c] EXCEPT !.pc = "prove", !.waits = 0]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes>>

---------------------------------------------------------------------------
Disk == \/ \E i \in Inputs : (IF EarlyEvent /\ i = "a" THEN EventFirst(i) \/ BytesLast(i) ELSE WriteFile(i) \/ Return(i))
        \/ \E f \in BOOLEAN : MakeDir(f)
        \/ RemoveDir
Refresh == (\E i \in Inputs : ReadFile(i)) \/ ListD \/ WatchD \/ ReadB \/ Publish
Question(c) == Prove(c) \/ ReadFirst(c) \/ ReadSecond(c) \/ Alone(c)
Next == Disk \/ Begin \/ Refresh \/ Fail \/ Crash \/ \E c \in Clients : Ask(c) \/ Question(c) \/ Reset(c)

(* An early refresh gives way to questions until one waits for it. While it *)
(* gives way it may still take a step, but nothing promises that it does.   *)
GivesWay ==
  /\ run.early /\ \E c \in Clients : ask[c].pc \notin Ended
  /\ Broken # "gives way to its own waiter" => Waiting = {}

Spec == Init /\ [][Next]_vars /\ WF_vars(Begin) /\ WF_vars(~GivesWay /\ Refresh)
             /\ \A c \in Clients : WF_vars(Question(c))

---------------------------------------------------------------------------
(* FRESH (ADR-15.2.1): every input an answer used is at least as new as the *)
(* last write of it that had returned when the question was sent.           *)
Fresh == \A c \in Clients : ask[c].pc = "answered" => \A i \in Inputs : ask[c].got[i] >= ask[c].floor[i]

(* REAL (ADR-15.2.1): an answer uses no value the disk has not held.        *)
Real == \A c \in Clients : \A i \in Inputs : ask[c].got[i] <= disk[i]

(* COHERENT (ADR-15.2.1): an answer reads one state from its first step to  *)
(* its last. Its inputs need not have held their values at one instant.     *)
Coherent == \A c \in Clients : ask[c].pc = "answered" => ask[c].got = ask[c].held

(* ONE INSTANT (ADR-15.2.3): a state the proof accepts is the disk as it    *)
(* stands, save writes whose call has not returned.                         *)
OneInstant == Proven => \A i \in Inputs :
                kept.val[i] = disk[i] \/ (i \in inflight /\ kept.val[i] + 1 = disk[i])

(* BOUNDED (ADR-15.2.3): a question waits for two refreshes at most.        *)
Bounded == \A c \in Clients : ask[c].waits <= 2

(* ANSWERED (ADR-15.2.3): every question ends, in an answer or a refusal.   *)
Answered == \A c \in Clients : ask[c].pc = "prove" ~> ask[c].pc \in {"answered", "refused"}
===========================================================================
