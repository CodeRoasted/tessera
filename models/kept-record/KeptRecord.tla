---------------------------- MODULE KeptRecord ----------------------------
(* CAN THE ENGINE KNOW THAT WHAT IT REMEMBERS IS STILL TRUE?                *)
(*                                                                          *)
(* tessr has a program that stays in the background, the engine. To answer  *)
(* at once, the engine keeps in memory what it read of a repository. People *)
(* and programs go on changing the files. Where the operating system cannot *)
(* tell the engine what changed, the engine looks for itself at each        *)
(* question. It keeps a record: each thing that it read, and what it got.   *)
(* Before it answers, it reads each thing in the record again. If all is as *)
(* recorded, it answers from memory. If not, it reads the repository again, *)
(* which is a refresh. ADR-15 says so in full, and calls this the reread.   *)
(*                                                                          *)
(* This file describes that method as a small machine: a few facts, and the *)
(* steps that change them. A checker, TLC, takes the steps in every possible*)
(* order and looks for an order that breaks a promise. If there is one, TLC *)
(* prints it step by step.                                                  *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - Fresh. Each thing in an answer is as it was at some moment between the *)
(*   question and the answer. So a change that was finished before the      *)
(*   question is in the answer.                                             *)
(* - Whole. An answer used all the things that it needs, and no other.      *)
(* - OneContent. An answer that uses a file twice uses the same text twice. *)
(* - Bounded. A question waits for two refreshes at most.                   *)
(* - Answered. Every question ends.                                         *)
(* It does not promise that an answer shows all files as they were at one   *)
(* single moment: a file may change while the engine reads the next one.    *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED. If one of these is false, a promise may fail. *)
(* - Each read goes into the record. Two tests look for one that does not.  *)
(* - The same things read give the same answer: nothing else decides it. A  *)
(*   test makes the answers again from the record alone.                    *)
(* - Reading a thing again shows whether it changed. The engine compares    *)
(*   the text itself, never its date.                                       *)
(* - What is stored under the name of its content never changes, and git    *)
(*   keeps it while something in git leads to it. Git's objects are such    *)
(*   things, so the record leaves them out. ADR-15 accepts the old answer   *)
(*   that one removed by hand would give.                                   *)
(* - The settings that decide how git reads its objects are not changed and *)
(*   put back within one refresh. broken-put-back.cfg shows the old answer  *)
(*   that this would give. ADR-15 accepts it.                               *)
(* - Git itself, and the settings of the program that started the engine,   *)
(*   stay the same while the engine runs. ADR-15 accepts this one too.      *)
(* - A step that stays possible is taken in the end. Answered needs it.     *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code of the engine. Tests do that.                                 *)
(* - Anything larger than the limits of the .cfg files: five things to      *)
(*   read, two programs that ask, four writes. A fault that needs more is   *)
(*   not seen.                                                              *)
(* - Whether an answer is right. It checks only whether it is old.          *)
(* - How long a step takes, and how much memory the engine uses.            *)
(* - A read that fails, and an engine that stops and starts again.          *)
(* - The faster way, where the operating system tells the engine what       *)
(*   changed. ../kept-answer/KeptAnswer.tla describes it.                   *)
(*                                                                          *)
(* THE FIVE INPUTS. Each stands for all the things of its kind. Each holds  *)
(* 0 or 1, and a write changes one into the other, so a second write puts   *)
(* the first content back.                                                  *)
(*   "n"  a file that names another one, such as a configuration. The       *)
(*        engine reads "x" only when "n" holds 1.                           *)
(*   "x"  the file that "n" names                                           *)
(*   "a"  a document, used twice: to judge it, and to show its text         *)
(*   "s"  the settings that decide how git reads its objects. The engine    *)
(*        reads them, then git uses them, then the engine looks at them     *)
(*        again before it keeps what git gave.                              *)
(*   "t"  a text that is read only when a question has to show it           *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from the release v1.7.4 of   *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-live-one.cfg KeptRecord.tla       *)
(* The first two lines of each .cfg file say what to expect and what it     *)
(* tries. A pass-*.cfg must end with "No error has been found". Only        *)
(* pass-live-one.cfg checks Answered. A broken-*.cfg takes away one rule    *)
(* of the engine, or one thing taken for granted, and must end in an        *)
(* error that says "violated": this shows that TLC sees the fault. After    *)
(* a change to this file, run it on a 1.8.0 build too: 1.7.4 can miss an    *)
(* error.                                                                   *)
EXTENDS Naturals, FiniteSets, TLC

CONSTANTS Clients, MaxWrites, Broken

Inputs == {"n", "x", "a", "s", "t"}
Content == {0, 1}

VARIABLES
  disk,      \* the content of each input now
  kept,      \* the memory, see State
  run,       \* the one refresh under way
  ask,       \* each client's question
  writes     \* writes made so far

vars == <<disk, kept, run, ask, writes>>

(* A state in memory.                                                       *)
(*   val     what was read of each input, and has, which inputs were read   *)
(*   twice   what the second use of "a" got                                 *)
(*   record  the inputs the proof reads again, and names, what it expects   *)
Zero == [i \in Inputs |-> 0]
NoState == [ok |-> FALSE, val |-> Zero, has |-> {}, twice |-> 0, record |-> {}, names |-> Zero]
NoRun == [on |-> FALSE, st |-> NoState, todo |-> {}, before |-> Zero, moved |-> FALSE, serves |-> {}]
Quiet == [pc |-> "idle", seen |-> [i \in Inputs |-> {}], held |-> NoState, same |-> FALSE, todo |-> {},
          shows |-> FALSE, waits |-> 0]
Active(c) == ask[c].pc \notin {"idle", "answered"}
OneMore(waits) == IF waits = 3 THEN 3 ELSE waits + 1

Init == disk \in {[Zero EXCEPT !["n"] = v] : v \in Content} /\ writes = 0
        /\ kept = NoState /\ run = NoRun /\ ask = [c \in Clients |-> Quiet]

---------------------------------------------------------------------------
Write(i) ==
  /\ writes < MaxWrites /\ writes' = writes + 1
  /\ i = "s" => (~run.on \/ ~run.moved \/ Broken = "put back during a refresh")
  /\ disk' = [disk EXCEPT ![i] = 1 - @]
  /\ ask' = [c \in Clients |-> IF Active(c) THEN [ask[c] EXCEPT !.seen[i] = @ \cup {1 - disk[i]}] ELSE ask[c]]
  /\ run' = IF i = "s" /\ run.on THEN [run EXCEPT !.moved = TRUE] ELSE run
  /\ UNCHANGED kept

---------------------------------------------------------------------------
Ask(c, shows) ==
  /\ ask[c].pc = "idle"
  /\ ask' = [ask EXCEPT ![c] = [Quiet EXCEPT !.pc = "prove", !.seen = [i \in Inputs |-> {disk[i]}], !.shows = shows]]
  /\ UNCHANGED <<disk, kept, run, writes>>

Wait(q) == [q EXCEPT !.pc = "wait", !.held = NoState, !.same = FALSE, !.todo = {},
                     !.waits = IF run.on THEN OneMore(@) ELSE @]
Prove(c) ==
  /\ ask[c].pc = "prove"
  /\ ask' = [ask EXCEPT ![c] =
       IF kept.ok THEN [@ EXCEPT !.pc = "check", !.held = kept, !.same = TRUE, !.todo = kept.record] ELSE Wait(@)]
  /\ UNCHANGED <<disk, kept, run, writes>>
Check(c, i) ==
  /\ ask[c].pc = "check" /\ i \in ask[c].todo
  /\ ask' = [ask EXCEPT ![c] = IF disk[i] = @.held.names[i] THEN [@ EXCEPT !.todo = @ \ {i}] ELSE Wait(@)]
  /\ UNCHANGED <<disk, kept, run, writes>>
Proven(c) ==
  /\ ask[c].pc = "check" /\ ask[c].todo = {}
  /\ ask' = [ask EXCEPT ![c].pc = "show"]
  /\ UNCHANGED <<disk, kept, run, writes>>

(* The state the question holds: the shared one, with what other questions  *)
(* added to it, or an older one that a refresh replaced.                    *)
View(c) == IF ask[c].same THEN kept ELSE ask[c].held
Added(st) == [st EXCEPT !.val["t"] = disk["t"], !.has = @ \cup {"t"}, !.names["t"] = disk["t"],
                        !.record = IF Broken = "a late read is not recorded" THEN @ ELSE @ \cup {"t"}]
Show(c) ==
  /\ ask[c].pc = "show"
  /\ LET st == IF ask[c].shows /\ "t" \notin View(c).has THEN Added(View(c)) ELSE View(c) IN
     /\ kept' = IF ask[c].same THEN [st EXCEPT !.ok = kept.ok] ELSE kept
     /\ ask' = [ask EXCEPT ![c].pc = "answered", ![c].held = st, ![c].same = FALSE]
  /\ UNCHANGED <<disk, run, writes>>
Reset(c) ==
  /\ ask[c].pc = "answered" /\ ask' = [ask EXCEPT ![c] = Quiet]
  /\ run' = [run EXCEPT !.serves = @ \ {c}]          \* a refresh serves questions, not clients
  /\ UNCHANGED <<disk, kept, writes>>

---------------------------------------------------------------------------
Waiting == {c \in Clients : ask[c].pc = "wait"}
Begin ==
  /\ ~run.on /\ Waiting # {}
  /\ run' = [NoRun EXCEPT !.on = TRUE, !.todo = {"s", "n", "a"},
                          !.before = IF Broken = "compared before and after" THEN disk ELSE Zero,
                          !.serves = {c \in Clients : Active(c)}]
  /\ ask' = [c \in Clients |-> IF c \in Waiting THEN [ask[c] EXCEPT !.waits = OneMore(@)] ELSE ask[c]]
  /\ UNCHANGED <<disk, kept, writes>>

Forgets(i) == \/ Broken = "an input is forgotten" /\ i = "x"
              \/ Broken = "an absence is not recorded" /\ disk[i] = 0
Took(st, i) == [st EXCEPT !.val[i] = disk[i], !.has = @ \cup {i}, !.names[i] = disk[i],
                          !.record = IF Forgets(i) THEN @ ELSE @ \cup {i}]
Read(i) ==
  /\ run.on /\ i \in run.todo \cap {"n", "x", "a"}
  /\ run' = [run EXCEPT !.st = Took(@, i),
                        !.todo = (@ \ {i}) \cup (IF i = "n" /\ disk[i] = 1 THEN {"x"} ELSE {})
                                           \cup (IF i = "a" THEN {"twice"} ELSE {})]
  /\ UNCHANGED <<disk, kept, ask, writes>>
ReadTwice ==
  /\ run.on /\ "twice" \in run.todo
  /\ run' = [run EXCEPT !.todo = @ \ {"twice"},
                        !.st.twice = IF Broken = "an input is read twice" THEN disk["a"] ELSE run.st.val["a"]]
  /\ UNCHANGED <<disk, kept, ask, writes>>
(* "s" is read by the engine when the refresh begins (names), then by git   *)
(* with the objects it names (val), then by the engine again (Publish).     *)
NameS ==
  /\ run.on /\ "s" \in run.todo
  /\ run' = [run EXCEPT !.st.names["s"] = disk["s"], !.st.record = @ \cup {"s"}, !.todo = (@ \ {"s"}) \cup {"git"}]
  /\ UNCHANGED <<disk, kept, ask, writes>>
GitReads ==
  /\ run.on /\ "git" \in run.todo
  /\ run' = [run EXCEPT !.st.val["s"] = disk["s"], !.st.has = @ \cup {"s"}, !.todo = @ \ {"git"}]
  /\ UNCHANGED <<disk, kept, ask, writes>>

Publish ==
  /\ run.on /\ run.todo = {}
  /\ LET around == Broken = "compared before and after"
         st == IF around THEN [run.st EXCEPT !.names = run.before] ELSE run.st
         sound == /\ around => \A i \in run.st.record : disk[i] = run.before[i]
                  /\ Broken # "not looked at again" => disk["s"] = st.names["s"]
         new == [st EXCEPT !.ok = sound]
         takes == IF Broken = "a late question takes the result" THEN Waiting ELSE Waiting \cap run.serves
     IN /\ kept' = new
        /\ ask' = [c \in Clients |->
             IF c \in takes THEN [ask[c] EXCEPT !.pc = "show", !.held = new, !.same = TRUE]
             ELSE IF c \in Waiting THEN [ask[c] EXCEPT !.pc = "prove"]
             ELSE IF ask[c].same THEN [ask[c] EXCEPT !.held = kept, !.same = FALSE] ELSE ask[c]]
  /\ run' = NoRun
  /\ UNCHANGED <<disk, writes>>

---------------------------------------------------------------------------
Refresh == NameS \/ GitReads \/ ReadTwice \/ Publish \/ \E i \in {"n", "x", "a"} : Read(i)
Question(c) == Prove(c) \/ Proven(c) \/ Show(c) \/ \E i \in Inputs : Check(c, i)
Next == (\E i \in Inputs : Write(i)) \/ Begin \/ Refresh
        \/ \E c \in Clients : Question(c) \/ Reset(c) \/ \E shows \in BOOLEAN : Ask(c, shows)
Spec == Init /\ [][Next]_vars /\ WF_vars(Begin) /\ WF_vars(Refresh) /\ \A c \in Clients : WF_vars(Question(c))

---------------------------------------------------------------------------
Got(c) == ask[c].held
Fresh == \A c \in Clients : ask[c].pc = "answered" =>
           \A i \in Got(c).has : Got(c).val[i] \in ask[c].seen[i]
Whole == \A c \in Clients : ask[c].pc = "answered" =>
           /\ {"n", "a", "s"} \subseteq Got(c).has /\ ("x" \in Got(c).has <=> Got(c).val["n"] = 1)
           /\ ask[c].shows => "t" \in Got(c).has
OneContent == \A c \in Clients : ask[c].pc = "answered" => Got(c).twice = Got(c).val["a"]
Bounded == \A c \in Clients : ask[c].waits <= 2
Answered == \A c \in Clients : ask[c].pc = "prove" ~> ask[c].pc = "answered"
Alike == Permutations(Clients)
===========================================================================
