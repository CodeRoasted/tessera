---- MODULE NumberEndings_TTrace_1798051919 ----
EXTENDS Sequences, TLCExt, NumberEndings, Toolbox, NumberEndings_TEConstants, Naturals, TLC

_expression ==
    LET NumberEndings_TEExpression == INSTANCE NumberEndings_TEExpression
    IN NumberEndings_TEExpression!expression
----

_trace ==
    LET NumberEndings_TETrace == INSTANCE NumberEndings_TETrace
    IN NumberEndings_TETrace!trace
----

_inv ==
    ~(
        TLCGet("level") = Len(_TETrace)
        /\
        grants = ({[e |-> 0, n |-> 1, h |-> 1], [e |-> 0, n |-> 2, h |-> 4]})
        /\
        wire = ({})
        /\
        at = ((c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {2}, led |-> [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]], held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]}, saw |-> {<<2, 4>>}, op |-> None]))
        /\
        late = (1)
        /\
        told = ({<<2, 4>>})
        /\
        left = ([mint |-> 0, button |-> 0, reset |-> 0, land |-> 1, rewind |-> 0, crash |-> 0])
        /\
        made = (4)
        /\
        past = ({})
        /\
        main = ([hor |-> 0, decl |-> FALSE, now |-> 2])
        /\
        rem = ([floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> [cnt |-> 1, id |-> 3, anc |-> {1, 3, 1000, 1001}, rows |-> {<<1, 1>>}, by |-> None, twice |-> FALSE]])
        /\
        home = (None)
    )
----

_init ==
    /\ home = _TETrace[1].home
    /\ made = _TETrace[1].made
    /\ at = _TETrace[1].at
    /\ wire = _TETrace[1].wire
    /\ grants = _TETrace[1].grants
    /\ told = _TETrace[1].told
    /\ rem = _TETrace[1].rem
    /\ main = _TETrace[1].main
    /\ left = _TETrace[1].left
    /\ late = _TETrace[1].late
    /\ past = _TETrace[1].past
----

_next ==
    /\ \E i,j \in DOMAIN _TETrace:
        /\ \/ /\ j = i + 1
              /\ i = TLCGet("level")
        /\ home  = _TETrace[i].home
        /\ home' = _TETrace[j].home
        /\ made  = _TETrace[i].made
        /\ made' = _TETrace[j].made
        /\ at  = _TETrace[i].at
        /\ at' = _TETrace[j].at
        /\ wire  = _TETrace[i].wire
        /\ wire' = _TETrace[j].wire
        /\ grants  = _TETrace[i].grants
        /\ grants' = _TETrace[j].grants
        /\ told  = _TETrace[i].told
        /\ told' = _TETrace[j].told
        /\ rem  = _TETrace[i].rem
        /\ rem' = _TETrace[j].rem
        /\ main  = _TETrace[i].main
        /\ main' = _TETrace[j].main
        /\ left  = _TETrace[i].left
        /\ left' = _TETrace[j].left
        /\ late  = _TETrace[i].late
        /\ late' = _TETrace[j].late
        /\ past  = _TETrace[i].past
        /\ past' = _TETrace[j].past

\* Uncomment the ASSUME below to write the states of the error trace
\* to the given file in Json format. Note that you can pass any tuple
\* to `JsonSerialize`. For example, a sub-sequence of _TETrace.
    \* ASSUME
    \*     LET J == INSTANCE Json
    \*         IN J!JsonSerialize("NumberEndings_TTrace_1798051919.json", _TETrace)

=============================================================================

 Note that you can extract this module `NumberEndings_TEExpression`
  to a dedicated file to reuse `expression` (the module in the 
  dedicated `NumberEndings_TEExpression.tla` file takes precedence 
  over the module `NumberEndings_TEExpression` below).

---- MODULE NumberEndings_TEExpression ----
EXTENDS Sequences, TLCExt, NumberEndings, Toolbox, NumberEndings_TEConstants, Naturals, TLC

expression == 
    [
        \* To hide variables of the `NumberEndings` spec from the error trace,
        \* remove the variables below.  The trace will be written in the order
        \* of the fields of this record.
        home |-> home
        ,made |-> made
        ,at |-> at
        ,wire |-> wire
        ,grants |-> grants
        ,told |-> told
        ,rem |-> rem
        ,main |-> main
        ,left |-> left
        ,late |-> late
        ,past |-> past
        
        \* Put additional constant-, state-, and action-level expressions here:
        \* ,_stateNumber |-> _TEPosition
        \* ,_homeUnchanged |-> home = home'
        
        \* Format the `home` variable as Json value.
        \* ,_homeJson |->
        \*     LET J == INSTANCE Json
        \*     IN J!ToJson(home)
        
        \* Lastly, you may build expressions over arbitrary sets of states by
        \* leveraging the _TETrace operator.  For example, this is how to
        \* count the number of times a spec variable changed up to the current
        \* state in the trace.
        \* ,_homeModCount |->
        \*     LET F[s \in DOMAIN _TETrace] ==
        \*         IF s = 1 THEN 0
        \*         ELSE IF _TETrace[s].home # _TETrace[s-1].home
        \*             THEN 1 + F[s-1] ELSE F[s-1]
        \*     IN F[_TEPosition - 1]
    ]

=============================================================================



Parsing and semantic processing can take forever if the trace below is long.
 In this case, it is advised to uncomment the module below to deserialize the
 trace from a generated binary file.

\*
\*---- MODULE NumberEndings_TETrace ----
\*EXTENDS IOUtils, NumberEndings, NumberEndings_TEConstants, TLC
\*
\*trace == IODeserialize("NumberEndings_TTrace_1798051919.bin", TRUE)
\*
\*=============================================================================
\*

---- MODULE NumberEndings_TETrace ----
EXTENDS NumberEndings, NumberEndings_TEConstants, TLC

trace == 
    <<
    ([grants |-> {},wire |-> {},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 2, button |-> 1, reset |-> 1, land |-> 2, rewind |-> 0, crash |-> 0],made |-> 0,past |-> {},main |-> [hor |-> 0, decl |-> TRUE, now |-> 1],rem |-> [floor |-> None, wit |-> None, ref |-> None],home |-> None]),
    ([grants |-> {},wire |-> {[hor |-> 0, floor |-> None, wit |-> None, t |-> "start", who |-> c1, com |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE], on |-> None, slow |-> FALSE, wasf |-> 0, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 2, button |-> 1, reset |-> 1, land |-> 2, rewind |-> 0, crash |-> 0],made |-> 0,past |-> {},main |-> [hor |-> 0, decl |-> TRUE, now |-> 1],rem |-> [floor |-> None, wit |-> None, ref |-> None],home |-> None]),
    ([grants |-> {},wire |-> {},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 2, button |-> 1, reset |-> 1, land |-> 2, rewind |-> 0, crash |-> 0],made |-> 0,past |-> {},main |-> [hor |-> 0, decl |-> TRUE, now |-> 1],rem |-> [floor |-> None, wit |-> None, ref |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]],home |-> None]),
    ([grants |-> {},wire |-> {[hor |-> 0, floor |-> None, wit |-> None, t |-> "mint", who |-> c1, com |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], on |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE], slow |-> FALSE, wasf |-> 0, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 1, button |-> 1, reset |-> 1, land |-> 2, rewind |-> 0, crash |-> 0],made |-> 1,past |-> {},main |-> [hor |-> 0, decl |-> TRUE, now |-> 1],rem |-> [floor |-> None, wit |-> None, ref |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 0, n |-> 1, h |-> 1]},wire |-> {},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 1, button |-> 1, reset |-> 1, land |-> 2, rewind |-> 0, crash |-> 0],made |-> 1,past |-> {},main |-> [hor |-> 0, decl |-> TRUE, now |-> 1],rem |-> [floor |-> None, wit |-> None, ref |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 0, n |-> 1, h |-> 1]},wire |-> {},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 1, button |-> 1, reset |-> 1, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 1,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> None, wit |-> None, ref |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 0, n |-> 1, h |-> 1]},wire |-> {[hor |-> 0, floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, t |-> "purge", who |-> c2, com |-> None, on |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], slow |-> FALSE, wasf |-> 0, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 1, button |-> 0, reset |-> 1, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 2,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> None, wit |-> None, ref |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 2, n |-> 1, h |-> 1]},wire |-> {},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 1, button |-> 0, reset |-> 1, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 2,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> None],home |-> None]),
    ([grants |-> {[e |-> 2, n |-> 1, h |-> 1]},wire |-> {[hor |-> 0, floor |-> None, wit |-> None, t |-> "start", who |-> c2, com |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE], on |-> None, slow |-> FALSE, wasf |-> 2, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 1, button |-> 0, reset |-> 1, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 2,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> None],home |-> None]),
    ([grants |-> {[e |-> 2, n |-> 1, h |-> 1]},wire |-> {},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]}, saw |-> {}, op |-> None]),late |-> 0,told |-> {},left |-> [mint |-> 1, button |-> 0, reset |-> 1, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 2,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 2, n |-> 1, h |-> 1]},wire |-> {[hor |-> 0, floor |-> None, wit |-> None, t |-> "reset", who |-> c2, com |-> [cnt |-> 1, id |-> 3, anc |-> {1, 3, 1000, 1001}, rows |-> {<<1, 1>>}, by |-> None, twice |-> FALSE], on |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE], slow |-> TRUE, wasf |-> 2, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> None, held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> None]),late |-> 1,told |-> {},left |-> [mint |-> 1, button |-> 0, reset |-> 0, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 3,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 2, n |-> 1, h |-> 1]},wire |-> {[hor |-> 0, floor |-> None, wit |-> None, t |-> "mint", who |-> c2, com |-> [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE], on |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE], slow |-> FALSE, wasf |-> 2, wasw |-> 0], [hor |-> 0, floor |-> None, wit |-> None, t |-> "reset", who |-> c2, com |-> [cnt |-> 1, id |-> 3, anc |-> {1, 3, 1000, 1001}, rows |-> {<<1, 1>>}, by |-> None, twice |-> FALSE], on |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE], slow |-> TRUE, wasf |-> 2, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {2}, led |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 4, n |-> 2, h |-> 4]]),late |-> 1,told |-> {},left |-> [mint |-> 0, button |-> 0, reset |-> 0, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 4,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 0, n |-> 2, h |-> 4], [e |-> 2, n |-> 1, h |-> 1]},wire |-> {[hor |-> 0, floor |-> None, wit |-> None, t |-> "reset", who |-> c2, com |-> [cnt |-> 1, id |-> 3, anc |-> {1, 3, 1000, 1001}, rows |-> {<<1, 1>>}, by |-> None, twice |-> FALSE], on |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE], slow |-> TRUE, wasf |-> 2, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {2}, led |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 4, n |-> 2, h |-> 4]]),late |-> 1,told |-> {},left |-> [mint |-> 0, button |-> 0, reset |-> 0, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 4,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 0, n |-> 2, h |-> 4], [e |-> 2, n |-> 1, h |-> 1]},wire |-> {[hor |-> 0, floor |-> None, wit |-> None, t |-> "reset", who |-> c2, com |-> [cnt |-> 1, id |-> 3, anc |-> {1, 3, 1000, 1001}, rows |-> {<<1, 1>>}, by |-> None, twice |-> FALSE], on |-> [cnt |-> 1, id |-> 1001, anc |-> {1001}, rows |-> {}, by |-> None, twice |-> FALSE], slow |-> TRUE, wasf |-> 2, wasw |-> 0]},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {2}, led |-> [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]], held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]}, saw |-> {<<2, 4>>}, op |-> None]),late |-> 1,told |-> {<<2, 4>>},left |-> [mint |-> 0, button |-> 0, reset |-> 0, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 4,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]],home |-> None]),
    ([grants |-> {[e |-> 0, n |-> 1, h |-> 1], [e |-> 0, n |-> 2, h |-> 4]},wire |-> {},at |-> (c1 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {}, led |-> [cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]], held |-> {[cnt |-> 0, id |-> 1000, anc |-> {1000}, rows |-> {}, by |-> None, twice |-> FALSE]}, saw |-> {}, op |-> [id |-> 1, n |-> 1, h |-> 1]] @@ c2 :> [main |-> [hor |-> 0, decl |-> TRUE, now |-> 1], mark |-> [kn |-> {2}, led |-> [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]], held |-> {[cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE], [cnt |-> 2, id |-> 4, anc |-> {4, 1001}, rows |-> {<<2, 4>>}, by |-> c2, twice |-> FALSE]}, saw |-> {<<2, 4>>}, op |-> None]),late |-> 1,told |-> {<<2, 4>>},left |-> [mint |-> 0, button |-> 0, reset |-> 0, land |-> 1, rewind |-> 0, crash |-> 0],made |-> 4,past |-> {},main |-> [hor |-> 0, decl |-> FALSE, now |-> 2],rem |-> [floor |-> [lines |-> {[p |-> 2, cnt |-> 1, k |-> 2, old |-> [cnt |-> 1, id |-> 1, anc |-> {1, 1000}, rows |-> {<<1, 1>>}, by |-> c1, twice |-> FALSE]]}, k |-> 2], wit |-> None, ref |-> [cnt |-> 1, id |-> 3, anc |-> {1, 3, 1000, 1001}, rows |-> {<<1, 1>>}, by |-> None, twice |-> FALSE]],home |-> None])
    >>
----


=============================================================================

---- MODULE NumberEndings_TEConstants ----
EXTENDS NumberEndings

CONSTANTS c1, c2

=============================================================================

---- CONFIG NumberEndings_TTrace_1798051919 ----
CONSTANTS
    Clones = { c1 , c2 }
    Drafts = { }
    None = None
    MaxMints = 2
    MaxButtons = 1
    MaxResets = 1
    MaxLands = 2
    MaxRewinds = 0
    MaxLate = 1
    MaxCrashes = 0
    StartsLocal = FALSE
    Open = { }
    Broken = "a reset is forced"
    None = None
    c1 = c1
    c2 = c2

INVARIANT
    _inv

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
\* Generated on Wed Dec 23 18:52:32 UTC 2026