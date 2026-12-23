------------------------ MODULE EngineEnvironment ------------------------
(* CAN TWO ENVIRONMENTS STOP EACH OTHER'S ENGINE FOR EVER?                  *)
(*                                                                          *)
(* tessr has a program that stays in the background, the engine. One engine *)
(* serves a clone, and a lock keeps a second one out. An engine answers     *)
(* only commands of its own environment. A command that finds the engine of *)
(* another environment stops it and starts one of its own (ADR-3.2.2).      *)
(*                                                                          *)
(* This file describes that as a small machine. A checker, TLC, takes the   *)
(* steps of all clients in every possible order.                            *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - Useful. No engine is stopped before it answered a command of its own   *)
(*   environment, unless the client that started it is gone.                *)
(* - Ended. Every command that is sent once is answered in the end.         *)
(*                                                                          *)
(* WHAT IT LEAVES OUT. The 2 s that an engine waits for its starter are a   *)
(* fact here: the engine knows when the starter is gone. A starter that     *)
(* lives and takes longer is not modelled. Nor are the deadline of a start  *)
(* and the engine's idle end. A client that asks without end can win each   *)
(* race for the lock: the runs with one take it that the others win once    *)
(* (LockWon). In tessr they fail at their start deadline instead.           *)
EXTENDS Naturals, FiniteSets

CONSTANTS
  Clients,   \* who sends commands
  Readers,   \* the clients whose commands compare the reading group alone
  Doors,     \* the readers that ask without end, as an editor does
  Whole,     \* [Clients -> the whole group of each]
  Reading,   \* [Clients -> the reading group of each]
  Commands,  \* how many commands each client sends
  MayDie,    \* whether a client may be killed
  Broken     \* "none", or the rule that is left out

VARIABLES
  engine,    \* the engine that holds the lock: up, who started it, whether it answered its own
  name,      \* its key, which a stop names
  starting,  \* the clients whose engine has started and has not tried the lock yet
  at,        \* where each client stands
  left,      \* the commands each has still to send
  refusedBy, \* the engine that refused each client
  useless    \* whether an engine was stopped before it was of use

vars == <<engine, name, starting, at, left, refusedBy, useless>>

Down == [up |-> FALSE]
Gone(c) == at[c] \in {"dead", "done"}
Own(c) == Whole[c] = Whole[engine.by] /\ Reading[c] = Reading[engine.by]
Served(c) == IF c \in Readers THEN Reading[c] = Reading[engine.by] ELSE Own(c)

\* An engine draws a new key, so its name is none that a stop on its way still holds.
Names == 0..Cardinality(Clients)
Held == {refusedBy[c] : c \in {d \in Clients : at[d] = "stopping"}}
NewName == CHOOSE n \in Names : n \notin Held /\ \A m \in Names : m \notin Held => n <= m

Init ==
  /\ engine = Down /\ name = 0 /\ starting = {} /\ useless = FALSE
  /\ at = [c \in Clients |-> "looking"]
  /\ left = [c \in Clients |-> Commands]
  /\ refusedBy = [c \in Clients |-> 0]

\* No engine holds the lock: the client starts one.
Start(c) ==
  /\ at[c] = "looking" /\ ~engine.up /\ c \notin starting
  /\ starting' = starting \cup {c}
  /\ UNCHANGED <<engine, name, at, left, refusedBy, useless>>

TakeLock(c) ==
  /\ c \in starting /\ ~engine.up
  /\ starting' = starting \ {c} /\ name' = NewName
  /\ engine' = [up |-> TRUE, by |-> c, answered |-> FALSE]
  /\ UNCHANGED <<at, left, refusedBy, useless>>

LoseLock(c) ==
  /\ c \in starting /\ engine.up
  /\ starting' = starting \ {c}
  /\ UNCHANGED <<engine, name, at, left, refusedBy, useless>>

Ask(c) ==
  /\ at[c] = "looking" /\ engine.up
  /\ at' = [at EXCEPT ![c] = "asking"]
  /\ UNCHANGED <<engine, name, starting, left, refusedBy, useless>>

Answer(c) ==
  /\ at[c] = "asking" /\ engine.up /\ Served(c)
  /\ left' = [left EXCEPT ![c] = IF c \in Doors THEN @ ELSE @ - 1]
  /\ at' = [at EXCEPT ![c] = IF c \notin Doors /\ left[c] = 1 THEN "done" ELSE "looking"]
  /\ engine' = [engine EXCEPT !.answered = @ \/ Own(c) \/ Broken = "any answer counts"]
  /\ UNCHANGED <<name, starting, refusedBy, useless>>

\* The refusal waits until the engine was of use to its own environment.
Refuse(c) ==
  /\ at[c] = "asking" /\ engine.up /\ ~Served(c)
  /\ engine.answered \/ Gone(engine.by) \/ Broken = "refuses at once"
  /\ at' = [at EXCEPT ![c] = "stopping"]
  /\ refusedBy' = [refusedBy EXCEPT ![c] = name]
  /\ UNCHANGED <<engine, name, starting, left, useless>>

\* The stop reaches the engine that refused, or none. Who was asking looks again.
Stop(c) ==
  /\ at[c] = "stopping"
  /\ IF engine.up /\ refusedBy[c] = name
       THEN /\ engine' = Down
            /\ useless' = (useless \/ ~(engine.answered \/ Gone(engine.by)))
            /\ at' = [d \in Clients |-> IF d = c \/ at[d] = "asking" THEN "looking" ELSE at[d]]
       ELSE /\ at' = [at EXCEPT ![c] = "looking"]
            /\ UNCHANGED <<engine, useless>>
  /\ UNCHANGED <<name, starting, left, refusedBy>>

Die(c) ==
  /\ MayDie /\ ~Gone(c)
  /\ at' = [at EXCEPT ![c] = "dead"]
  /\ UNCHANGED <<engine, name, starting, left, refusedBy, useless>>

AllEnded == \A c \in Clients : Gone(c)

Command(c) == Start(c) \/ Ask(c) \/ Answer(c) \/ Refuse(c) \/ Stop(c)
Next == \/ \E c \in Clients : Command(c) \/ TakeLock(c) \/ LoseLock(c) \/ Die(c)
        \/ AllEnded /\ UNCHANGED vars

Spec == /\ Init /\ [][Next]_vars
        /\ \A c \in Clients : WF_vars(Command(c)) /\ WF_vars(TakeLock(c)) /\ WF_vars(LoseLock(c))

\* The same, where a client that goes on trying wins the lock at last.
LockWon == Spec /\ \A c \in Clients : SF_vars(Start(c)) /\ SF_vars(TakeLock(c))

Useful == ~useless
Ended == \A c \in Clients \ Doors : <>Gone(c)

\* The groups of the runs. Clients are named by number.
Apart == [c \in Clients |-> c]
Alike == [c \in Clients |-> 0]
Pair == [c \in Clients |-> IF c = 3 THEN 1 ELSE c]
===========================================================================
