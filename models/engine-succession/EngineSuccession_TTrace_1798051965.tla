---- MODULE EngineSuccession_TTrace_1798051965 ----
EXTENDS Sequences, TLCExt, Toolbox, Naturals, TLC, EngineSuccession, EngineSuccession_TEConstants

_expression ==
    LET EngineSuccession_TEExpression == INSTANCE EngineSuccession_TEExpression
    IN EngineSuccession_TEExpression!expression
----

_trace ==
    LET EngineSuccession_TETrace == INSTANCE EngineSuccession_TETrace
    IN EngineSuccession_TETrace!trace
----

_prop ==
    ~<>[](
        kills = (0)
        /\
        conn = ((<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]))
        /\
        disk = (1)
        /\
        file = (2)
        /\
        known = ((w1 :> 1))
        /\
        left = ({})
        /\
        idles = (1)
        /\
        lock = (2)
        /\
        client = ((w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "done", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> "ok"] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]))
        /\
        landed = ((w1 :> 1))
        /\
        eng = (<<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>)
    )
----

_init ==
    /\ landed = _TETrace[1].landed
    /\ conn = _TETrace[1].conn
    /\ file = _TETrace[1].file
    /\ disk = _TETrace[1].disk
    /\ idles = _TETrace[1].idles
    /\ lock = _TETrace[1].lock
    /\ kills = _TETrace[1].kills
    /\ left = _TETrace[1].left
    /\ eng = _TETrace[1].eng
    /\ known = _TETrace[1].known
    /\ client = _TETrace[1].client
----

_next ==
    /\ \E i,j \in DOMAIN _TETrace:
        /\ \/ /\ j = i + 1
              /\ i = TLCGet("level")
        /\ landed  = _TETrace[i].landed
        /\ landed' = _TETrace[j].landed
        /\ conn  = _TETrace[i].conn
        /\ conn' = _TETrace[j].conn
        /\ file  = _TETrace[i].file
        /\ file' = _TETrace[j].file
        /\ disk  = _TETrace[i].disk
        /\ disk' = _TETrace[j].disk
        /\ idles  = _TETrace[i].idles
        /\ idles' = _TETrace[j].idles
        /\ lock  = _TETrace[i].lock
        /\ lock' = _TETrace[j].lock
        /\ kills  = _TETrace[i].kills
        /\ kills' = _TETrace[j].kills
        /\ left  = _TETrace[i].left
        /\ left' = _TETrace[j].left
        /\ eng  = _TETrace[i].eng
        /\ eng' = _TETrace[j].eng
        /\ known  = _TETrace[i].known
        /\ known' = _TETrace[j].known
        /\ client  = _TETrace[i].client
        /\ client' = _TETrace[j].client

\* Uncomment the ASSUME below to write the states of the error trace
\* to the given file in Json format. Note that you can pass any tuple
\* to `JsonSerialize`. For example, a sub-sequence of _TETrace.
    \* ASSUME
    \*     LET J == INSTANCE Json
    \*         IN J!JsonSerialize("EngineSuccession_TTrace_1798051965.json", _TETrace)

=============================================================================

 Note that you can extract this module `EngineSuccession_TEExpression`
  to a dedicated file to reuse `expression` (the module in the 
  dedicated `EngineSuccession_TEExpression.tla` file takes precedence 
  over the module `EngineSuccession_TEExpression` below).

---- MODULE EngineSuccession_TEExpression ----
EXTENDS Sequences, TLCExt, Toolbox, Naturals, TLC, EngineSuccession, EngineSuccession_TEConstants

expression == 
    [
        \* To hide variables of the `EngineSuccession` spec from the error trace,
        \* remove the variables below.  The trace will be written in the order
        \* of the fields of this record.
        landed |-> landed
        ,conn |-> conn
        ,file |-> file
        ,disk |-> disk
        ,idles |-> idles
        ,lock |-> lock
        ,kills |-> kills
        ,left |-> left
        ,eng |-> eng
        ,known |-> known
        ,client |-> client
        
        \* Put additional constant-, state-, and action-level expressions here:
        \* ,_stateNumber |-> _TEPosition
        \* ,_landedUnchanged |-> landed = landed'
        
        \* Format the `landed` variable as Json value.
        \* ,_landedJson |->
        \*     LET J == INSTANCE Json
        \*     IN J!ToJson(landed)
        
        \* Lastly, you may build expressions over arbitrary sets of states by
        \* leveraging the _TETrace operator.  For example, this is how to
        \* count the number of times a spec variable changed up to the current
        \* state in the trace.
        \* ,_landedModCount |->
        \*     LET F[s \in DOMAIN _TETrace] ==
        \*         IF s = 1 THEN 0
        \*         ELSE IF _TETrace[s].landed # _TETrace[s-1].landed
        \*             THEN 1 + F[s-1] ELSE F[s-1]
        \*     IN F[_TEPosition - 1]
    ]

=============================================================================



Parsing and semantic processing can take forever if the trace below is long.
 In this case, it is advised to uncomment the module below to deserialize the
 trace from a generated binary file.

\*
\*---- MODULE EngineSuccession_TETrace ----
\*EXTENDS IOUtils, TLC, EngineSuccession, EngineSuccession_TEConstants
\*
\*trace == IODeserialize("EngineSuccession_TTrace_1798051965.bin", TRUE)
\*
\*=============================================================================
\*

---- MODULE EngineSuccession_TETrace ----
EXTENDS TLC, EngineSuccession, EngineSuccession_TEConstants

trace == 
    <<
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 0,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "idle", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 0, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "idle", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 0,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 0, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "idle", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 0,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 0, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 0,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 0, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 0,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 1, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 0,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 1, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 1, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "holds", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 0,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 1, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 1, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "stop", held |-> FALSE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "serves", build |-> 1, stop |-> "asked", queue |-> <<<<"engine", 0>>>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 1, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "serves", build |-> 1, stop |-> "asked", queue |-> <<<<"engine", 0>>>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "serves", build |-> 1, stop |-> "asked", queue |-> <<<<"engine", 0>>>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "lock", n |-> 1, goal |-> "write", held |-> FALSE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "serves", build |-> 1, stop |-> "taken", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "serves", build |-> 1, stop |-> "taken", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "drained", build |-> 1, stop |-> "taken", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "head", to |-> 1, what |-> "stop", saw |-> 0]),disk |-> 1,file |-> 1,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "drained", build |-> 1, stop |-> "taken", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "closed", to |-> 1, what |-> "stop", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "cleaned", build |-> 1, stop |-> "taken", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 1,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "cleaned", build |-> 1, stop |-> "taken", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 0,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "boot", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 0,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "holds", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "file", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "head", to |-> 2, what |-> "write", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "go", to |-> 2, what |-> "write", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "body", to |-> 2, what |-> "write", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "queued", to |-> 2, what |-> "write", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<<<w1, 1>>>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "running", to |-> 2, what |-> "write", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 0),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<w1, 1>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "running", to |-> 2, what |-> "write", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 0),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 1),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> TRUE, who |-> <<w1, 1>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "ok", to |-> 2, what |-> "write", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 1),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "answer", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> ""] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 1),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>]),
    ([kills |-> 0,conn |-> (<<w1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<w1, 2>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0] @@ <<s1, 1>> :> [at |-> "none", to |-> 0, what |-> "none", saw |-> 0]),disk |-> 1,file |-> 2,known |-> (w1 :> 1),left |-> {},idles |-> 1,lock |-> 2,client |-> (w1 :> [build |-> 1, to |-> 0, saw |-> 9, pc |-> "done", n |-> 1, goal |-> "write", held |-> TRUE, began |-> 2, out |-> "ok"] @@ s1 :> [build |-> 1, to |-> 1, saw |-> 9, pc |-> "release", n |-> 1, goal |-> "stop", held |-> TRUE, began |-> 0, out |-> ""]),landed |-> (w1 :> 1),eng |-> <<[at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "serves", build |-> 1, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]], [at |-> "gone", build |-> 0, stop |-> "no", queue |-> <<>>, job |-> [landed |-> FALSE, who |-> <<"none", 0>>]]>>])
    >>
----


=============================================================================

---- MODULE EngineSuccession_TEConstants ----
EXTENDS EngineSuccession

CONSTANTS w1, s1

=============================================================================

---- CONFIG EngineSuccession_TTrace_1798051965 ----
CONSTANTS
    Writers = { w1 }
    Readers = { }
    Stoppers = { s1 }
    MaxEngines = 6
    MaxKills = 0
    MaxIdles = 1
    MaxUpgrades = 0
    MayGiveUp = FALSE
    Broken = "a stop waits for any lock"
    w1 = w1
    s1 = s1

PROPERTY
    _prop

CHECK_DEADLOCK
    \* CHECK_DEADLOCK off because of PROPERTY or INVARIANT above.
    FALSE

INIT
    _init

NEXT
    _next

CONSTANT
    _TETrace <- _trace

ALIAS
    _expression
=============================================================================
\* Generated on Wed Dec 23 18:53:05 UTC 2026