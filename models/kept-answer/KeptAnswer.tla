---------------------------- MODULE KeptAnswer ----------------------------
(* CAN AN ANSWER FROM MEMORY BE OUT OF DATE?                                *)
(*                                                                          *)
(* tessr has a program that stays in the background, the engine. To answer  *)
(* at once, the engine keeps in memory what it read of a repository. People *)
(* and programs go on changing the files. The kernel, the core of the       *)
(* operating system, can watch files and folders for the engine and tell it *)
(* of each change. Such a notice is an event, and events wait in a queue    *)
(* until the engine reads them. ADR-15 says how the engine uses them so     *)
(* that it never answers from an old memory.                                *)
(*                                                                          *)
(* This file describes that method as a small machine: a few facts, and the *)
(* steps that change them. A step is a program that writes a file, or the   *)
(* engine that reads one. A checker, TLC, then takes the steps in every     *)
(* possible order and looks for an order that breaks a promise. If there is *)
(* one, TLC prints it step by step.                                         *)
(*                                                                          *)
(* THE METHOD IS DECIDED, NOT BUILT (ADR-15.2). Today's engine has no       *)
(* watcher, and what it keeps in memory rests on other rules. So this model *)
(* checks the design, and says nothing about the engine that runs today.    *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - Fresh. A change that was finished before the question was sent is in   *)
(*   the answer.                                                            *)
(* - Real. An answer holds nothing that was never on the disk.              *)
(* - Coherent. An answer uses the same memory from its start to its end,    *)
(*   even if the engine reads the disk again meanwhile.                     *)
(* - OneInstant. When the engine accepts its memory, that memory is what    *)
(*   the disk holds at that moment. Only a write that is not finished may   *)
(*   be missing from it.                                                    *)
(* - Bounded. A question waits for two readings of the disk at most.        *)
(* - Answered. Every question ends, with an answer or with an error.        *)
(* It does not promise that an answer shows all files as they were at one   *)
(* single moment: a file may change while the engine reads the next one.    *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED. If one of these is false, a promise may fail. *)
(* - The event of a write is in the queue once the new bytes can be read,   *)
(*   and before the writing program goes on. ADR-15 measured it on Linux.   *)
(* - When the queue is full, the kernel drops events and says so.           *)
(* - The engine knows every file that can change an answer. Tests look for  *)
(*   a forgotten one. This model cannot.                                    *)
(* - The engine checks its memory in one step. The real one takes several,  *)
(*   all after the question came, and Fresh needs no more than that.        *)
(* - A step that stays possible is taken in the end. Answered needs it.     *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code of the engine. Tests do that.                                 *)
(* - Anything larger than the limits of the .cfg files: four inputs, two    *)
(*   programs that ask, four writes. A fault that needs more is not seen.   *)
(* - Whether an answer is right. It checks only whether it is old.          *)
(* - How long a step takes, and how much memory the engine uses.            *)
(* - The slower ways of ADR-15, for a computer where no event can be had.   *)
(* - How the engine reads only a part of a document again, and the          *)
(*   comparison it makes before it stops.                                   *)
(* - Some rare changes: a write through a shared memory mapping, a disk     *)
(*   mounted over a folder, a watched folder that is renamed, and two       *)
(*   programs that write one file at the same moment.                       *)
(* - An upgrade of tessr. The engine sees it as it sees a change of "a" or  *)
(*   of "c" below, but then it stops.                                       *)
(*                                                                          *)
(* THE FOUR INPUTS. Each stands for all the files of its kind (ADR-15.2.2). *)
(*   "a"  a file in the folder R. R always exists and is always watched.    *)
(*        The file has a watch of its own too: a program can write to it    *)
(*        through a second name in another folder (a hard link), and R's    *)
(*        watch does not see that.                                          *)
(*   "D"  the list of the files in a folder inside R, which comes and goes  *)
(*   "b"  a file in D                                                       *)
(*   "c"  what is not watched, and is read again at each question           *)
(* The value of an input is the number of times it changed, so an old value *)
(* is a smaller number.                                                     *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from the release v1.7.4 of   *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-live-one.cfg KeptAnswer.tla       *)
(* The first two lines of each .cfg file say what to expect and what it     *)
(* tries. A pass-*.cfg must end with "No error has been found". Only the    *)
(* two pass-live files check Answered. A broken-*.cfg takes away one rule   *)
(* of the engine, or one promise of the kernel, and must end in an error    *)
(* that says "violated": this shows that TLC sees the fault.                *)
(* On a busy computer, with "-workers 2", the longest runs took 21 minutes  *)
(* (pass-safe-two) and 15 (pass-safe-writes). Most take under a minute.     *)
(* TLC 1.7.4 can miss a fault (tlaplus/tlaplus issue 1515), so run a        *)
(* changed model on a 1.8.0 build too. The two must agree.                  *)
(*                                                                          *)
(* HOW TO READ THE REST. Each block below is one step: first the lines that *)
(* say when it can happen, then what it changes. x' is x after the step.    *)
(*   /\ and      \/ or      ~ not      => implies      # is not equal to    *)
(*   \A for all      \E there is      \in is in      \notin is not in       *)
(*   \cup both sets together     \cap what two sets share                   *)
(*   S \ T is S without what is in T      {} is the empty set               *)
(*   [k |-> v] is a record whose field k holds v                            *)
(*   [f EXCEPT ![k] = v] is f with k set to v, and @ is the old value       *)
(*   UNCHANGED lists what a step leaves alone                               *)
(*   P ~> Q means that after P, Q always comes                              *)
(*   [][Next]_vars means that every step is one of Next, or changes nothing *)
(*   WF_vars(S) means that S, if it stays possible, is taken in the end     *)
EXTENDS Naturals, FiniteSets, TLC

CONSTANTS Clients,      \* the programs that ask
          MaxWrites,    \* writes in one possible history, of all inputs
          MaxAsks,      \* questions one client sends
          QueueCap,     \* events the kernel holds before it drops them
          MaxCrashes,   \* engine restarts
          MayFail,      \* whether reading the disk may end in an error, any number of times
          Broken        \* "none", or the one rule or promise taken away

Inputs == {"a", "D", "b", "c"}
ByEvent == {"a", "D", "b"}         \* the watched inputs

VARIABLES
  disk,      \* the value of each input
  exists,    \* whether D exists
  inflight,  \* writes whose new bytes can be read and whose program does not go on yet
  returned,  \* the value of each input as of the last write that finished
  writes,    \* writes made so far
  queue,     \* changed inputs the kernel has queued
  lost,      \* the kernel dropped events and says so
  watching,  \* what the kernel watches for this engine: "R", "D", and "a" for the file's own watch
  epoch,     \* how many times the engine found events in the queue
  moved,     \* for each input, the epoch of its last event
  kept,      \* the memory: ok (there is one), val (its values), epoch (when its reading began)
  run,       \* the one reading under way, a refresh: on, early, epoch, val, todo (steps left), serves (see Begin)
  ask,       \* each client's question, see below
  crashes

(* A question's fields.                                                     *)
(*   pc      where it stands. idle, then prove. If the memory is accepted:  *)
(*           first, second, answered. If not: wait, and then first, or      *)
(*           prove again. After an error: alone, lists, and first or refused*)
(*   floor   the value each input had when the question was sent            *)
(*   held    the memory it took                                             *)
(*   got     what its answer read                                           *)
(*   n       the questions this client has sent                             *)
(*   waits   the refreshes this question waited for                         *)

vars == <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, ask, crashes>>

Zero == [i \in Inputs |-> 0]
NoState == [ok |-> FALSE, epoch |-> 0, val |-> Zero]
NoRun == [on |-> FALSE, early |-> FALSE, epoch |-> 0, val |-> Zero, todo |-> {}, serves |-> {}]
Quiet == [pc |-> "idle", floor |-> Zero, held |-> Zero, got |-> Zero, n |-> 0, waits |-> 0]
Ended == {"idle", "answered", "refused"}
OneMore(waits) == IF waits = 3 THEN 3 ELSE waits + 1     \* three is already too many, and TLC needs an end

Init ==
  /\ disk = Zero /\ exists = FALSE /\ inflight = {} /\ returned = Zero /\ writes = 0
  /\ queue = {} /\ lost = FALSE /\ watching = {"R"} /\ epoch = 0 /\ moved = Zero
  /\ kept = NoState /\ run = NoRun /\ ask = [c \in Clients |-> Quiet] /\ crashes = 0

---------------------------------------------------------------------------
(* THE DISK. A write has two moments: its bytes can be read, then its event *)
(* is queued and the writing program goes on. "link" is a write to "a"      *)
(* through its second name.                                                 *)

Target(w) == IF w = "link" THEN "a" ELSE w
BeingWritten(i) == \E w \in inflight : Target(w) = i

Covered(w) == CASE w \in {"a", "D"} -> "R" \in watching
                [] w = "b"          -> "D" \in watching
                [] w = "link"       -> "a" \in watching
                [] OTHER            -> FALSE

Notify(w) ==
  LET told == IF Covered(w) THEN {Target(w)} ELSE {} IN
  IF Cardinality(queue \cup told) <= QueueCap
  THEN queue' = queue \cup told /\ lost' = lost
  ELSE queue' = queue /\ lost' = TRUE

EarlyEvent == Broken = "event before the bytes"

Write(w) ==
  /\ writes < MaxWrites /\ ~BeingWritten(Target(w))
  /\ w = "b" => exists
  /\ disk' = [disk EXCEPT ![Target(w)] = @ + 1]
  /\ inflight' = inflight \cup {w} /\ writes' = writes + 1
  /\ UNCHANGED <<exists, returned, queue, lost, watching, epoch, moved, kept, run, ask, crashes>>

Return(w) ==
  /\ w \in inflight
  /\ inflight' = inflight \ {w} /\ returned' = [returned EXCEPT ![Target(w)] = disk[Target(w)]]
  /\ Notify(w)
  /\ UNCHANGED <<disk, exists, writes, watching, epoch, moved, kept, run, ask, crashes>>

(* Another file takes the place and the name of "a". The watch of the old   *)
(* file does not pass to the new one.                                       *)
Replace ==
  /\ writes < MaxWrites /\ ~BeingWritten("a")
  /\ disk' = [disk EXCEPT !["a"] = @ + 1] /\ returned' = [returned EXCEPT !["a"] = disk["a"] + 1]
  /\ writes' = writes + 1 /\ Notify("a") /\ watching' = watching \ {"a"}
  /\ UNCHANGED <<exists, inflight, epoch, moved, kept, run, ask, crashes>>

(* Only for broken-event-first.cfg: the event, then the bytes.              *)
EventFirst ==
  /\ writes < MaxWrites /\ ~BeingWritten("a")
  /\ inflight' = inflight \cup {"a"} /\ writes' = writes + 1 /\ Notify("a")
  /\ UNCHANGED <<disk, exists, returned, watching, epoch, moved, kept, run, ask, crashes>>
BytesLast ==
  /\ "a" \in inflight
  /\ disk' = [disk EXCEPT !["a"] = @ + 1] /\ inflight' = inflight \ {"a"}
  /\ returned' = [returned EXCEPT !["a"] = disk["a"] + 1]
  /\ UNCHANGED <<exists, writes, queue, lost, watching, epoch, moved, kept, run, ask, crashes>>

(* D arrives, empty or with b in it.                                        *)
MakeDir(filled) ==
  /\ writes < MaxWrites /\ ~exists /\ ~BeingWritten("b")
  /\ exists' = TRUE /\ writes' = writes + 1
  /\ disk' = [disk EXCEPT !["D"] = @ + 1, !["b"] = IF filled THEN @ + 1 ELSE @]
  /\ returned' = [returned EXCEPT !["D"] = disk["D"] + 1, !["b"] = IF filled THEN disk["b"] + 1 ELSE @]
  /\ Notify("D")
  /\ UNCHANGED <<inflight, watching, epoch, moved, kept, run, ask, crashes>>

(* D goes with b in it, and the kernel's watch on D ends.                   *)
RemoveDir ==
  /\ writes < MaxWrites /\ exists /\ ~BeingWritten("b")
  /\ exists' = FALSE /\ writes' = writes + 1
  /\ disk' = [disk EXCEPT !["D"] = @ + 1, !["b"] = @ + 1]
  /\ returned' = [returned EXCEPT !["D"] = disk["D"] + 1, !["b"] = disk["b"] + 1]
  /\ Notify("D") /\ watching' = watching \ {"D"}
  /\ UNCHANGED <<inflight, epoch, moved, kept, run, ask, crashes>>

---------------------------------------------------------------------------
(* THE PROOF, by which the engine accepts its memory. It empties the queue  *)
(* and notes, for each input named there, the epoch. It never erases such a *)
(* note. When events were dropped, any input may have changed.              *)

News == queue \cup (IF lost /\ Broken # "overflow ignored" THEN ByEvent ELSE {})
EpochAfter == IF News = {} THEN epoch ELSE epoch + 1
MovedAfter == [i \in Inputs |-> IF i \in News THEN epoch + 1 ELSE moved[i]]
Drained == queue' = {} /\ lost' = FALSE /\ epoch' = EpochAfter /\ moved' = MovedAfter

(* Nothing moved since the reading of this memory began, and what is not    *)
(* watched is still the same.                                               *)
Proven ==
  /\ kept.ok
  /\ Broken # "no proof" => \A i \in ByEvent : MovedAfter[i] <= kept.epoch
  /\ Broken # "unwatched file not read" => kept.val["c"] = disk["c"]

---------------------------------------------------------------------------
(* A QUESTION.                                                              *)

Ask(c) ==
  /\ ask[c].pc = "idle" /\ ask[c].n < MaxAsks
  /\ ask' = [ask EXCEPT ![c] = [Quiet EXCEPT !.pc = "prove", !.floor = returned, !.n = ask[c].n + 1]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

(* A question that must wait takes the refresh under way or, if there is    *)
(* none, starts one (Begin).                                                *)
Prove(c) ==
  /\ ask[c].pc = "prove" /\ Drained
  /\ ask' = [ask EXCEPT ![c].pc = IF Proven THEN "first" ELSE "wait",
                        ![c].held = IF Proven THEN kept.val ELSE @,
                        ![c].waits = IF ~Proven /\ run.on THEN OneMore(@) ELSE @]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, watching, kept, run, crashes>>

(* The answer is made in two steps, so that a refresh can end between them. *)
Source(c) == IF Broken = "state changed in place" THEN kept.val ELSE ask[c].held
ReadFirst(c) ==
  /\ ask[c].pc = "first"
  /\ ask' = [ask EXCEPT ![c].pc = "second", ![c].got = [i \in Inputs |-> IF i \in {"a", "c"} THEN Source(c)[i] ELSE 0]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>
ReadSecond(c) ==
  /\ ask[c].pc = "second"
  /\ ask' = [ask EXCEPT ![c].pc = "answered", ![c].got = [i \in Inputs |-> IF i \in {"a", "c"} THEN @[i] ELSE Source(c)[i]]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

(* The refresh it waited for ended in an error. The question reads the disk *)
(* for itself, in two steps, and ends with its answer or its own error.     *)
Alone(c) ==
  /\ \/ /\ ask[c].pc = "alone"
        /\ ask' = [ask EXCEPT ![c].pc = "lists", ![c].held = [@ EXCEPT !["a"] = disk["a"], !["c"] = disk["c"]]]
     \/ /\ ask[c].pc = "lists"
        /\ ask' = [ask EXCEPT ![c].pc = "first", ![c].held = [@ EXCEPT !["D"] = disk["D"], !["b"] = disk["b"]]]
     \/ /\ ask[c].pc \in {"alone", "lists"} /\ MayFail
        /\ ask' = [ask EXCEPT ![c].pc = "refused"]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

Reset(c) ==   \* the client has its answer and may ask again
  /\ ask[c].pc \in {"answered", "refused"}
  /\ ask' = [ask EXCEPT ![c] = [Quiet EXCEPT !.n = ask[c].n]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, run, crashes>>

---------------------------------------------------------------------------
(* A REFRESH: the engine reads again what moved, and keeps the result. One  *)
(* runs at a time. A waiting question starts it, or an event does, early.   *)
(* It serves the questions that came before it began: whatever it reads, or *)
(* finds unchanged, it does so after they were sent.                        *)

Waiting == {c \in Clients : ask[c].pc = "wait"}

(* The steps left in todo are the inputs to read, and two watches to set:   *)
(* "own", the file a's own watch, and "in", the watch on D.                 *)
Begin ==
  /\ ~run.on
  /\ Waiting # {} \/ (kept.ok /\ (queue # {} \/ lost))
  /\ Drained
  /\ LET stale == IF kept.ok THEN {i \in ByEvent : MovedAfter[i] > kept.epoch} ELSE ByEvent
         more  == (IF "a" \in stale THEN {"own"} ELSE {}) \cup (IF "D" \in stale THEN {"b"} ELSE {})
     IN run' = [on |-> TRUE, early |-> Waiting = {}, epoch |-> EpochAfter, val |-> kept.val,
                todo |-> stale \cup more \cup {"c"}, serves |-> {c \in Clients : ask[c].pc \in {"prove", "wait"}}]
  /\ kept' = IF Broken = "events forgotten by a failed refresh" THEN [kept EXCEPT !.epoch = EpochAfter] ELSE kept
  /\ ask' = [c \in Clients |-> IF c \in Waiting THEN [ask[c] EXCEPT !.waits = OneMore(@)] ELSE ask[c]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, watching, crashes>>

(* A file or a folder is watched before it is read, so that no change falls *)
(* between the two. The second line of each watch step turns that around,   *)
(* for broken-listed-first.cfg.                                             *)
ReadFirstThenWatch == Broken = "listed before it is watched"

WatchA ==
  /\ run.on /\ "own" \in run.todo
  /\ ReadFirstThenWatch => "a" \notin run.todo
  /\ run' = [run EXCEPT !.todo = @ \ {"own"}]
  /\ watching' = IF Broken = "only folders are watched" THEN watching ELSE watching \cup {"a"}
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, epoch, moved, kept, ask, crashes>>
WatchD ==
  /\ run.on /\ "in" \in run.todo
  /\ ReadFirstThenWatch => "b" \notin run.todo
  /\ run' = [run EXCEPT !.todo = @ \ {"in"}]
  /\ watching' = IF exists /\ (Broken = "empty directory not watched" => disk["b"] # 0) THEN watching \cup {"D"} ELSE watching
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, epoch, moved, kept, ask, crashes>>

ListD ==
  /\ run.on /\ "D" \in run.todo
  /\ run' = [run EXCEPT !.todo = (@ \ {"D"}) \cup (IF exists THEN {"in"} ELSE {}), !.val["D"] = disk["D"]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes>>

Read(i) ==
  /\ run.on /\ i \in run.todo
  /\ i = "a" => ("own" \notin run.todo \/ ReadFirstThenWatch)
  /\ i = "b" => ("D" \notin run.todo /\ ("in" \notin run.todo \/ ReadFirstThenWatch))
  /\ run' = [run EXCEPT !.todo = @ \ {i}, !.val[i] = disk[i]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, ask, crashes>>

(* The result is kept even if something moved meanwhile: that event is      *)
(* later than the reading, so the next proof refuses it. A question that    *)
(* came after the refresh began proves again.                               *)
Publish ==
  /\ run.on /\ run.todo = {}
  /\ kept' = [ok |-> TRUE, val |-> run.val,
              epoch |-> IF Broken = "stamped when the reading ends" THEN epoch ELSE run.epoch]
  /\ LET takes == CASE Broken = "a late question takes the result" -> Waiting
                    [] Broken = "every question proves again" -> {}
                    [] OTHER -> Waiting \cap run.serves
     IN ask' = [c \in Clients |-> IF c \in takes THEN [ask[c] EXCEPT !.pc = "first", !.held = run.val]
                                 ELSE IF c \in Waiting THEN [ask[c] EXCEPT !.pc = "prove"] ELSE ask[c]]
  /\ run' = NoRun
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, crashes>>

Fail ==   \* the refresh ends in an error and keeps nothing
  /\ run.on /\ MayFail /\ run' = NoRun
  /\ ask' = [c \in Clients |-> IF c \notin Waiting THEN ask[c]
               ELSE [ask[c] EXCEPT !.pc = IF Broken = "a failed refresh is tried again" THEN "prove" ELSE "alone"]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes, queue, lost, watching, epoch, moved, kept, crashes>>

(* The engine dies, with its memory and its watches. The client sends its   *)
(* question again to the next engine, which counts the waits anew.          *)
Crash ==
  /\ crashes < MaxCrashes /\ crashes' = crashes + 1
  /\ queue' = {} /\ lost' = FALSE /\ watching' = {"R"} /\ epoch' = 0 /\ moved' = Zero /\ run' = NoRun
  /\ kept' = IF Broken = "state survives a restart" THEN [kept EXCEPT !.epoch = 0] ELSE NoState
  /\ ask' = [c \in Clients |-> IF ask[c].pc \in Ended THEN ask[c] ELSE [ask[c] EXCEPT !.pc = "prove", !.waits = 0]]
  /\ UNCHANGED <<disk, exists, inflight, returned, writes>>

---------------------------------------------------------------------------
(* ALL THE STEPS TOGETHER.                                                  *)

Disk == \/ \E w \in {"a", "link", "b", "c"} : ~(EarlyEvent /\ w = "a") /\ (Write(w) \/ Return(w))
        \/ EarlyEvent /\ (EventFirst \/ BytesLast)
        \/ Replace \/ RemoveDir \/ \E filled \in BOOLEAN : MakeDir(filled)
Refresh == WatchA \/ ListD \/ WatchD \/ Publish \/ \E i \in {"a", "b", "c"} : Read(i)
Question(c) == Prove(c) \/ ReadFirst(c) \/ ReadSecond(c) \/ Alone(c)
Next == Disk \/ Begin \/ Refresh \/ Fail \/ Crash \/ \E c \in Clients : Ask(c) \/ Question(c) \/ Reset(c)

(* An early refresh lets questions go first, until one waits for it. While  *)
(* it does, it may still take a step, but nothing says that it must.        *)
GivesWay ==
  /\ run.early /\ \E c \in Clients : ask[c].pc \notin Ended
  /\ Broken # "gives way to its own waiter" => Waiting = {}

Spec == Init /\ [][Next]_vars /\ WF_vars(Begin) /\ WF_vars(~GivesWay /\ Refresh)
             /\ \A c \in Clients : WF_vars(Question(c))

---------------------------------------------------------------------------
(* THE PROMISES of the first page, as TLC checks them. ADR-15.2.1 states    *)
(* the first three, ADR-15.2.3 the others.                                  *)

Fresh == \A c \in Clients : ask[c].pc = "answered" => \A i \in Inputs : ask[c].got[i] >= ask[c].floor[i]

Real == \A c \in Clients : \A i \in Inputs : ask[c].got[i] <= disk[i]

Coherent == \A c \in Clients : ask[c].pc = "answered" => ask[c].got = ask[c].held

OneInstant == Proven => \A i \in Inputs :
                kept.val[i] = disk[i] \/ (BeingWritten(i) /\ kept.val[i] + 1 = disk[i])

Bounded == \A c \in Clients : ask[c].waits <= 2

Answered == \A c \in Clients : ask[c].pc = "prove" ~> ask[c].pc \in {"answered", "refused"}

(* Two clients differ by their name alone. So the largest runs try only one *)
(* of two orders that are the same once the names are exchanged.            *)
Alike == Permutations(Clients)
===========================================================================
