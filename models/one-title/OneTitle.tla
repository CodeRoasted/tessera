------------------------------ MODULE OneTitle ------------------------------
(* A CITATION OF A SECTION MEANS A TITLE. WHEN THE PAGE CHANGES, DOES IT    *)
(* KEEP ITS MEANING, OR IS IT ASKED ABOUT?                                  *)
(*                                                                          *)
(* A line cites a section by its address, `DEC-3.2`. It means the title     *)
(* that stood there when the line was written (ADR-6.2). To tell where that *)
(* section is now, `tessr check` finds the page in the commit that wrote    *)
(* the line, then follows the title from version to version. This file is   *)
(* that rule, with one page, one line and two branches, as a small machine: *)
(* a few facts, and the acts that change them. A checker, TLC, takes the    *)
(* acts in every possible order and looks for one that breaks a promise. If *)
(* there is one, it prints it act by act.                                   *)
(*                                                                          *)
(* WHAT IT PROMISES, in every order that TLC tries:                         *)
(* - KeptOrQuestioned. Where the check says nothing, the address holds the  *)
(*   section that the author of the line meant.                             *)
(* - RightRepair. Where the check gives a new address, that address holds   *)
(*   it.                                                                    *)
(* - OneCommand. In every state that asks, one answer ends the question:    *)
(*   `tessr fix confirm`, or `tessr fix renumber` where the section is      *)
(*   elsewhere. Where the page holds it no more, the answer is to take the  *)
(*   line out; where the number leads to no page, that comes first.         *)
(* - QuietMerge. Where both sides of a merge hold the line and neither is   *)
(*   asked, the merge asks nothing. It holds with one title once:           *)
(*   found-asked-at-the-merge.cfg shows where it does not.                  *)
(* - AnswerLands. Where a branch answers a question of the other one, and   *)
(*   brings nothing else, the merge asks nothing.                           *)
(*                                                                          *)
(* THE LIMITS. All but the last are let in by their names in Limits.        *)
(* - "exchanged in one step", the one silence that the owner accepts. In    *)
(*   one step, another section takes the title of the cited one, which has  *)
(*   it no more; or its title and its text, where the title stands twice.   *)
(*   A merged branch is one step. Only a line that went with it is excused. *)
(* - "a rewrite is not told". After a rebase or a squash that nobody tells  *)
(*   to the check, a line means what its address holds in the new commit.   *)
(* - "a line not committed first". A line is written, then the page changes *)
(*   before any commit: nothing records what stood between.                 *)
(* - "an answer not committed first". The page changes after the answer and *)
(*   before its commit: the same.                                           *)
(* - A line that cites a draft is not judged until the draft has a number.  *)
(*                                                                          *)
(* WHAT IT TAKES FOR GRANTED.                                               *)
(* - Git names the commit that wrote a line, and tells the check the old    *)
(*   commit of a rebase or a squash. A merge gives each part the text of    *)
(*   the side that changed it. Two sides that both change the page are not  *)
(*   merged here. A line of the moves file that both wrote stands once in   *)
(*   the merge, or twice: git does both.                                    *)
(* - A page that reads the same did not change. Two sections with one       *)
(*   title and one text can change places and leave no trace, in git or     *)
(*   anywhere: the line then means the one that stands at its address.      *)
(* - What the Ledger records is true: the texts and the titles of the page, *)
(*   and which file was the draft.                                          *)
(* - The number leads to the right page now, or the check refuses for that  *)
(*   (Bound), and each step of the history follows the page rightly. The    *)
(*   other page stays at its name: names that change hands are ADR-5.2's.   *)
(* - A person who answers a question answers it rightly, before a merge,    *)
(*   while it is in progress, or once it is made.                           *)
(* - A merge in progress is judged as the commit it becomes (ADR-6.2): the  *)
(*   scenes of AC-243 put that to the code.                                 *)
(*                                                                          *)
(* WHAT IT DOES NOT CHECK.                                                  *)
(* - The code. A test puts every small page to the pure function that       *)
(*   `check` calls, beside a statement of this rule.                        *)
(* - A line written before its section stood, so no state finds a page      *)
(*   absent; and a second line, so one answer never serves two meanings.    *)
(* - Labels, addresses made of a title, two sections at one address,        *)
(*   sections in sections, a change of form, relocations, lines alike, a    *)
(*   section that moves to another page, a version that no reader reads.    *)
(* - Anything larger than the limits of the .cfg files.                     *)
(* - How often a right citation is asked about.                             *)
(*                                                                          *)
(* HOW TO RUN IT. Take Java, and tla2tools.jar from a release of            *)
(* tlaplus/tlaplus on GitHub. In this folder:                               *)
(*   java -jar tla2tools.jar -config pass-one-branch.cfg OneTitle.tla       *)
(* The first line of each .cfg file says what to expect. A pass-*.cfg must  *)
(* end with "No error has been found", with the count of states it names. A *)
(* broken-*.cfg takes one clause out, and must end in a violation. A        *)
(* found-*.cfg shows a limit, and ends in one too. TLCEval changes no       *)
(* value: it makes the checker compute one once. The last block of the      *)
(* first page of ../kept-answer/KeptAnswer.tla explains the signs.          *)
EXTENDS Naturals, Sequences, FiniteSets, TLC

CONSTANTS
  Starts,     \* the pages a history can begin with: two sections with one text, "stubs", each its own, "own", or none, "items";
              \* "one" section, one retitled and not committed yet, "away", or one that a line cites already, "cited"
  Drafted,    \* TRUE: the page begins as a draft, with no number
  MaxActs,    \* how many acts
  MaxCommits, \* how many commits
  Stranger,   \* another page can be added: "none", "unknown", which no Ledger knows, or "known", another document's
  Branches,   \* TRUE: there is a second branch
  Kinds,      \* which acts on a page: "insert", "remove", "retitle", "reword", "head", "back", "answer"; and "open": a merge can be
              \* left in progress, for a person to change or to answer before its commit
  Titles,     \* the titles that a new section, or a retitle, can take: one that the page held before comes back
  Old,        \* TRUE: the history can begin with answers given years ago
  Free,       \* the names a page can take
  Broken,     \* the clause taken out, "" for none
  Limits      \* the limits let in, each a stated one

VARIABLES
  commits,    \* the commits, in the order they were made
  heads,      \* the last commit of "main" and of "work"
  on,         \* the branch checked out
  tree,       \* the files as they are now, committed or not
  merging,    \* the commit that a merge in progress brings in, 0 for none, and the answers that git gave that merge
  record,     \* what the Ledger recorded of the page: its last name, its texts, its titles
  meant,      \* the section that the author of the line meant
  acts        \* how many acts were done; a commit, a switch and a merge are not counted

vars == <<commits, heads, on, tree, merging, record, meant, acts>>

Nil   == [head |-> 0, secs |-> <<>>]   \* no page
None  == [id |-> 0, title |-> 0, text |-> 99]   \* no section
Draft == "draft"
Names == Free
Places == Names \cup {Draft}

(* A section: who it is, which no check can read, its title and its text. Text 0 is empty, text 1 is a stub's. *)
Sec(id, text) == [id |-> id, title |-> id, text |-> text]
Texts(id) == {1, 10 + id}   \* what a new section holds: a stub's text, or one of its own
Page(s) == [head |-> 1, secs |-> CASE s = "stubs" -> <<Sec(1, 1), Sec(2, 1)>>
                                   [] s = "own"   -> <<Sec(1, 11), Sec(2, 12)>>
                                   [] s = "items" -> <<Sec(1, 0), Sec(2, 0)>>
                                   [] s \in {"one", "away", "cited"} -> <<Sec(1, 11)>>]
Strange == [head |-> 9, secs |-> <<Sec(8, 18), [id |-> 9, title |-> 1, text |-> 19]>>]   \* its second section has a title of ours

Tip  == heads[on]
Other == IF on = "main" THEN "work" ELSE "main"
Doc(t) == t.files[t.at]
NoMerge == [with |-> 0, answers |-> {}]
Clean == tree = commits[Tip].tree /\ merging = NoMerge
NoLine == [addr |-> 0, by |-> 0]
Range(s) == {s[i] : i \in 1..Len(s)}

(* An answer: the section that stood at `addr` with the title `from` is the one that stands at `at` with the title `to`. It is a
   `confirm` line where the two addresses are one, a `section` line where they are two. `text` is the body before the step, which
   0.1.0.dev7 reads. `n` tells a line apart from the same line written before it. *)
Past(to) == [addr |-> 1, from |-> 1, at |-> 1, to |-> to, text |-> 1, n |-> 1]

Init ==
  \E s \in Starts, past \in {{}} \cup IF Old THEN {{Past(1), Past(2)}} ELSE {} :
    LET at == IF Drafted THEN Draft ELSE "a"
        t  == [files |-> [n \in Places |-> IF n = at THEN Page(s) ELSE Nil], at |-> at, relinks |-> {},
               line |-> IF s = "cited" THEN [addr |-> 1, by |-> 1] ELSE NoLine, answers |-> past]
    IN /\ commits = <<[tree |-> t, first |-> 0, second |-> 0]>>
       /\ heads = [main |-> 1, work |-> 1] /\ on = "main" /\ merging = NoMerge
       /\ tree = IF s = "away" THEN [t EXCEPT !.files[at].secs[1].title = 2] ELSE t
       /\ record = IF Drafted THEN [last |-> "", docs |-> {}, heads |-> {}]
                   ELSE [last |-> "a", docs |-> {Page(s)}, heads |-> {1}]
       /\ meant = (IF s = "cited" THEN 1 ELSE 0) /\ acts = 0

(* -------------------- the page, from version to version -------------------- *)

(* Everything here is read of a tree `t` that stands on the commit `tip`. *)
RECURSIVE Above(_)
Above(c) == IF c = 0 THEN {} ELSE TLCEval({c} \cup Above(commits[c].first) \cup Above(commits[c].second))

RECURSIVE Chain(_)
Chain(c) == IF c = 0 THEN <<>> ELSE <<c>> \o Chain(commits[c].first)

(* A merge in progress is the commit `Merging`, which its own commit will be. The parents of a commit are those of a merge alone. *)
Merging == MaxCommits + 1
Parents(c) == IF c = Merging THEN {Tip, merging.with} ELSE IF c = 0 \/ commits[c].second = 0 THEN {} ELSE {commits[c].first, commits[c].second}
Brings(c) == IF c = Merging THEN Above(Tip) \cup Above(merging.with) ELSE Above(c)

(* The page is followed over one step under its name, or moved with its text whole to a free name. *)
Linked(old, new) ==
  /\ old.at # Draft \/ new.at = Draft
  /\ \/ old.at = new.at
     \/ Doc(old) = Doc(new) /\ old.files[new.at] = Nil

(* The versions of the tree, newest first, and how many of them the page is followed through. *)
Versions(t, tip) == LET c == TLCEval(Chain(tip)) IN <<t>> \o [i \in 1..Len(c) |-> commits[c[i]].tree]
RECURSIVE Reach(_, _)
Reach(line, i) == IF i = Len(line) THEN i ELSE IF ~Linked(line[i + 1], line[i]) THEN i ELSE Reach(line, i + 1)

(* Whose a file is, as the Ledger recorded texts and titles, and as the grant of a draft says. *)
Whose(n, doc) == IF Stranger = "known" /\ doc.head = 9 THEN "another's"
                 ELSE IF n = Draft \/ doc \in record.docs \/ doc.head \in record.heads THEN "ours" ELSE "nobody's"

(* Which file of an old commit was the page: found, absent by a proof, or not told. *)
Stood(t, now) ==
  LET held == {n \in Places : t.files[n] # Nil /\ Whose(n, t.files[n]) # "another's"}
      ours == {n \in held : Whose(n, t.files[n]) = "ours"}
      had  == IF Broken = "nobody's file at the page's name is the page" /\ ours = {} THEN held \cap {now.at, record.last} ELSE ours
  IN IF Broken = "the page is looked for at its present name"
     THEN IF t.files[now.at] = Nil THEN [kind |-> "absent"] ELSE [kind |-> "found", doc |-> t.files[now.at]]
     ELSE IF held = {} THEN [kind |-> "absent"]
     ELSE IF Cardinality(had) = 1 THEN [kind |-> "found", doc |-> t.files[CHOOSE n \in had : TRUE]]
     ELSE [kind |-> "not told"]

(* The versions of the page from the commit that wrote the line, oldest first, each compared with the next. `told` is what is
   known of the first one. A commit of a merged branch is compared with the commit where it enters the first parents, as one step:
   the page there is the file of the same name, or the one that came whole, unless the record names another. Where the page is
   not followed that far back, the record alone tells it. *)
Pages(t, tip, now) ==   \* `now`: 0, or Merging where `t` is the tree of the merge in progress
  LET line   == TLCEval(Versions(t, tip))
      chain  == TLCEval(<<now>> \o Chain(tip))
      by     == t.line.by
      enters == {i \in 1..Len(chain) : by \in Brings(chain[i])}
      in     == CHOOSE i \in enters : \A j \in enters : j <= i
      last   == TLCEval(Reach(line, 1))
      old    == commits[by].tree
      stood  == TLCEval(Stood(old, t))
      came   == {n \in Places : old.files[n] # Nil /\ Whose(n, old.files[n]) # "another's"
                                 /\ (n = line[in].at \/ (old.files[n] = Doc(line[in]) /\ old.files[line[in].at] = Nil))}
      From(i) == [j \in 1..i |-> Doc(line[i + 1 - j])]
      Said(i) == [j \in 1..i |-> line[i + 1 - j].answers]
      Made(i) == [j \in 1..i |-> chain[i + 1 - j]]
      Whole(i) == [told |-> "found", docs |-> From(i), said |-> Said(i), made |-> Made(i)]
      After(kind, doc, i) == [told |-> kind, docs |-> <<doc>> \o From(i), said |-> <<old.answers>> \o Said(i),
                              made |-> <<by>> \o Made(i)]
  IN IF in <= last /\ chain[in] = by THEN Whole(in)
     ELSE IF stood.kind = "found" THEN After("found", stood.doc, IF in <= last THEN in ELSE last)
     ELSE IF in <= last /\ Cardinality(came) = 1 THEN After("found", old.files[CHOOSE n \in came : TRUE], in)
     ELSE After(stood.kind, Nil, IF in <= last THEN in ELSE last)

(* -------------------- the rule -------------------- *)

At(doc, k) == IF k \in 1..Len(doc.secs) THEN doc.secs[k] ELSE None
With(doc, title) == {i \in 1..Len(doc.secs) : doc.secs[i].title = title}
Read(doc)        == [i \in 1..Len(doc.secs) |-> <<doc.secs[i].title, doc.secs[i].text>>]   \* what a check can read of a page
Alike(doc, s)    == {i \in 1..Len(doc.secs) : doc.secs[i].title = s.title /\ doc.secs[i].text = s.text}

(* Clauses 1 and 2: where the section at k is in the next version, 0 where nothing tells. A page that did not change asks nothing. *)
Next1(old, new, k) ==
  LET s == At(old, k)
      n == At(new, k)
      was == IF Broken = "a title twice before is no doubt" THEN 1 ELSE Cardinality(With(old, s.title))
      is  == With(new, s.title)
      one == \/ Cardinality(is) = 1
             \/ (Broken = "a title twice after is no doubt" /\ is # {})
  IN IF Read(old) = Read(new) THEN k
     ELSE IF was = 1 /\ one THEN CHOOSE i \in is : \A j \in is : i <= j
     ELSE IF /\ n # None /\ n.title = s.title
             /\ n.text = s.text \/ Broken = "its text can change"
             /\ \/ Broken = "another can be the same"
                \/ Broken = "its text can change"
                \/ Cardinality(Alike(old, s)) = 1 /\ Cardinality(Alike(new, n)) = 1 THEN k
     ELSE IF Broken = "the same text is the same section" /\ n # None /\ n.text = s.text /\ s.text # 0 THEN k
     ELSE 0

(* Clause 3: the answers of the moves file. An answer speaks of two versions: the one that asks, and the first one that holds the
   answer. So it says nothing of a version that already held it, years later. The answers that one version brings are read one
   after the other, and one counts only where the page holds its new title once. `Said(said, i, s)` is what version s holds, the last version too, and none before it since version i. *)
Copies(answers, a) == {b \in answers : [b EXCEPT !.n = 1] = [a EXCEPT !.n = 1]}
Said(said, i, s) == {a \in said[s] \ UNION {said[j] : j \in i..s - 1} : Copies(said[s], a) \subseteq said[Len(said)]}
RECURSIVE Led(_, _)
Led(answers, nodes) ==
  LET more == TLCEval(nodes \cup {<<a.at, a.to>> : a \in {b \in answers : <<b.addr, b.from>> \in nodes}})
  IN IF more = nodes THEN nodes ELSE Led(answers, more)
Ends(answers, node, doc) ==
  LET first == {<<a.at, a.to>> : a \in {b \in answers : <<b.addr, b.from>> = node}}
      Once(title) == Cardinality(With(doc, title)) = 1 \/ Broken = "an answer is taken where the title stands twice"
  IN {m \in (IF Broken = "answers are not read one after the other" THEN first ELSE Led(answers, first)) : At(doc, m[1]).title = m[2] /\ Once(m[2])}
(* Where the answers put the section `node` of version i: a version and an address, or nothing. *)
Nowhere == [at |-> 0, by |-> 0]

(* An answer that the merge itself writes is given by one who sees what it joins: it counts. git's union gives a line at most as
   often as the parents hold it together, so the lines beyond that are the merge's own. *)
Own(new, c) ==
  LET Times(p, a) == Cardinality(Copies(commits[p].tree.answers, a))
      RECURSIVE All(_, _)
      All(ps, a) == IF ps = {} THEN 0 ELSE LET p == CHOOSE p \in ps : TRUE IN Times(p, a) + All(ps \ {p}, a)
  IN IF Parents(c) = {} \/ Broken = "an answer of the merge itself does not count" THEN {}
     ELSE {a \in new : a.n > All(Parents(c), a)}

(* Any other answer that a merge brings was given on a branch. So the parents that hold the line are judged too: the merge asks if
   one of them does, unless another one, whose page is the page of the merge, does not. *)
RECURSIVE Judge(_, _, _)
Vouched(c, cited, doc) ==
  \/ Parents(c) = {} \/ Broken = "the parents of a merge are not judged"
  \/ LET held  == {p \in Parents(c) : commits[p].tree.line = cited}
         quiet == TLCEval({p \in held : Judge(commits[p].tree, p, 0).kind # "asked"})
     IN \/ quiet = held
        \/ Broken # "one parent that asks is enough" /\ \E p \in quiet : Read(Doc(commits[p].tree)) = Read(doc)

Told(pages, cited, i, node, text) ==
  LET docs == pages.docs
      said == pages.said
      n    == Len(docs)
      own  == TLCEval([s \in i + 1..n |-> Ends(Own(Said(said, i, s), pages.made[s]), node, docs[s])])
      ends == [s \in i + 1..n |-> IF Cardinality(own[s]) = 1 THEN own[s] ELSE Ends(Said(said, i, s), node, docs[s])]
      good == {s \in i + 1..n : Cardinality(own[s]) = 1 \/ (Cardinality(ends[s]) = 1 /\ Vouched(pages.made[s], cited, docs[s]))}
      ever == Ends(IF Broken = "the text before is the key" THEN {a \in said[n] : a.addr # node[1] \/ a.from # node[2] \/ a.text = text}
                   ELSE said[n], node, docs[i + 1])
  IN IF Broken \in {"an answer is for ever", "the text before is the key"}
     THEN IF Cardinality(ever) = 1 THEN [at |-> (CHOOSE m \in ever : TRUE)[1], by |-> i + 1] ELSE Nowhere
     ELSE IF good = {} THEN Nowhere
     ELSE LET s == CHOOSE s \in good : \A z \in good : s <= z IN [at |-> (CHOOSE m \in ends[s] : TRUE)[1], by |-> s]

(* The one silence that the owner accepts, at the step from version i. Another section takes the title of the cited one, which has
   it no more; or its title and its text, where the title stands twice. And what the heading takes for granted: the page reads
   the same. *)
Taken(old, new, was, is) ==
  LET Had(doc, id)  == \E s \in Range(doc.secs) : s.id = id /\ s.title = was.title
      Same(doc, id) == \E s \in Range(doc.secs) : s.id = id /\ s.title = was.title /\ s.text = was.text
  IN /\ was.id = meant /\ is.id # meant /\ is.title = was.title
     /\ \/ ~Had(old, is.id) /\ ~Had(new, meant)
        \/ is.text = was.text /\ ~Same(old, is.id) /\ ~Same(new, meant)
        \/ Read(old) = Read(new)

(* From version to version, from the section at k of version i: where it ends, or 0 and the version that asks; and whether the
   accepted silence was met. *)
RECURSIVE Walk(_, _, _, _, _)
Walk(pages, cited, i, k, taken) ==
  IF i = Len(pages.docs) THEN [to |-> k, at |-> i, from |-> k, taken |-> taken]
  ELSE LET s == TLCEval(At(pages.docs[i], k))
           j == TLCEval(Next1(pages.docs[i], pages.docs[i + 1], k))
           t == TLCEval(Told(pages, cited, i, <<k, s.title>>, s.text))
       IN IF j # 0 THEN Walk(pages, cited, i + 1, j, taken \/ Taken(pages.docs[i], pages.docs[i + 1], s, At(pages.docs[i + 1], j)))
          ELSE IF t.at # 0 THEN Walk(pages, cited, t.by, t.at, taken)
          ELSE [to |-> 0, at |-> i, from |-> k, taken |-> taken]

(* A page that is not told: the answer names the address and the title that it holds now, both twice. *)
Start(pages, cited, k) ==
  IF pages.told # "not told" THEN [at |-> k, by |-> 1]
  ELSE LET n    == Len(pages.docs)
           Good(s) == {a \in Said(pages.said, 1, s) : a.addr = k /\ a.at = k /\ a.from = a.to /\ At(pages.docs[s], k).title = a.to
                                                      /\ Cardinality(With(pages.docs[s], a.to)) = 1}
           good == {s \in 2..n : Good(s) # {} /\ (Own(Good(s), pages.made[s]) # {} \/ Vouched(pages.made[s], cited, pages.docs[s]))}
       IN IF good = {} THEN Nowhere ELSE [at |-> k, by |-> CHOOSE s \in good : \A z \in good : s <= z]

(* The number leads to the page: at the name the Ledger recorded last, at one a relink line gives, or moved whole from one. *)
Bound(t, tip) == LET line == TLCEval(Versions(t, tip)) IN \E i \in 1..Reach(line, 1) : line[i].at \in {record.last} \cup t.relinks

Silent(why) == [kind |-> "silent", why |-> why, to |-> 0, taken |-> FALSE]
Asked(why)  == [kind |-> "asked", why |-> why, to |-> 0, taken |-> FALSE]
Judge(t, tip, by) ==
  LET k     == t.line.addr
      now   == At(Doc(t), k)
      line  == TLCEval(Versions(t, tip))
      last  == TLCEval(Reach(line, 1))
      chain == <<by>> \o Chain(tip)
      pages == TLCEval(Pages(t, tip, by))
      start == TLCEval(Start(pages, t.line, k))
      done  == TLCEval(Walk(pages, t.line, start.by, start.at, FALSE))
      Plain == IF now = None THEN Asked("none") ELSE Silent("absent")
  IN IF ~Bound(t, tip) THEN Asked("unbound")
     ELSE IF t.line.by = 0 THEN IF now = None THEN Asked("none") ELSE Silent("new")
     ELSE IF Broken = "a page tied back begins again" /\ \A i \in 1..last : i = 1 \/ t.line.by \notin Brings(chain[i]) THEN Silent("begins")
     ELSE IF last = 1 /\ t # line[2] /\ Broken = "a tie not committed is an answer" THEN Silent("tie")
     ELSE IF pages.told = "absent" THEN Plain
     ELSE IF pages.told = "not told" /\ Broken = "a page not told is no page" THEN Plain
     ELSE IF start.at = 0 THEN Asked("not told")
     ELSE IF pages.told = "found" /\ At(pages.docs[1], k) = None THEN Plain
     ELSE [kind |-> IF done.to = 0 THEN "asked" ELSE IF done.to = k THEN "silent" ELSE "stale", why |-> "walk", to |-> done.to,
           taken |-> done.taken]
Now == IF merging = NoMerge THEN 0 ELSE Merging
Answer == Judge(tree, Tip, Now)
Excused == Answer.taken /\ "exchanged in one step" \notin Limits

(* What a person answers, who knows which section the line meant: it stands here now. 0 where the page holds it no more, and the
   answer is to take the line out. `tessr fix confirm` where it is the address of the line, `tessr fix renumber` where it is
   another: that rewrites the line too. *)
Here == LET at == {i \in 1..Len(Doc(tree).secs) : Doc(tree).secs[i].id = meant} IN IF at = {} THEN 0 ELSE CHOOSE i \in at : TRUE
(* Where other sections have the same title, the person first gives each of them another one. *)
Named ==
  LET doc    == Doc(tree)
      others == {i \in 1..Len(doc.secs) : i # Here /\ doc.secs[i].title = At(doc, Here).title}
  IN IF Broken = "an answer is taken where the title stands twice" THEN tree
     ELSE [tree EXCEPT !.files[tree.at].secs = [i \in 1..Len(doc.secs) |-> IF i \in others THEN [doc.secs[i] EXCEPT !.title = 30 + doc.secs[i].id] ELSE doc.secs[i]]]
Given(t) ==
  LET pages == TLCEval(Pages(t, Tip, Now))
      start == TLCEval(Start(pages, t.line, t.line.addr))
      done  == TLCEval(Walk(pages, t.line, start.by, start.at, FALSE))
      since == IF start.at = 0 THEN 1 ELSE done.at   \* the version that asks
      title == At(Doc(t), Here).title
      was   == At(pages.docs[done.at], done.from)
      a     == IF start.at = 0 THEN [addr |-> t.line.addr, from |-> title, at |-> Here, to |-> title, text |-> 0]
               ELSE [addr |-> done.from, from |-> was.title, at |-> Here, to |-> title, text |-> was.text]
      held  == {b.n : b \in {b \in t.answers \cup UNION {pages.said[v] : v \in since..Len(pages.said)} :
                             [addr |-> b.addr, from |-> b.from, at |-> b.at, to |-> b.to, text |-> b.text] = a}}
      Has(p) == Cardinality({b \in commits[p].tree.answers : [b EXCEPT !.n = 1] = [addr |-> a.addr, from |-> a.from, at |-> a.at, to |-> a.to, text |-> a.text, n |-> 1]})
      both  == IF Now = 0 THEN 0 ELSE Has(Tip) + Has(merging.with)   \* what git can make of the two parents
      times == IF Broken = "the same line is written once" THEN 1 ELSE 1 + (IF both > Cardinality(held) THEN both ELSE Cardinality(held))
  IN {[addr |-> a.addr, from |-> a.from, at |-> a.at, to |-> a.to, text |-> a.text, n |-> n] : n \in 1..times}
Answered ==
  LET t == TLCEval(Named)
      j == TLCEval(Judge(t, Tip, Now))
  IN IF j.kind = "silent" THEN t
     ELSE IF j.kind = "stale" THEN [t EXCEPT !.line = [addr |-> j.to, by |-> 0]]
     ELSE [t EXCEPT !.answers = @ \cup Given(t), !.line = IF Here = t.line.addr THEN @ ELSE [addr |-> Here, by |-> 0]]

(* -------------------- the acts -------------------- *)

Act == acts < MaxActs /\ acts' = acts + 1
(* A line is committed before the page it cites changes again: the comparison is with the last commit. *)
Written == tree.line.addr = 0 \/ tree.line.by # 0 \/ "a line not committed first" \in Limits
(* So is an answer. *)
Kept == tree.answers = (IF merging = NoMerge THEN commits[Tip].tree.answers ELSE merging.answers) \/ "an answer not committed first" \in Limits
Put(doc) == [tree EXCEPT !.files[tree.at] = doc]
Edit ==
  LET doc == Doc(tree)
      secs == doc.secs
      Becomes(new) == tree' = Put([doc EXCEPT !.secs = new])
      Used == UNION {UNION {{s.id : s \in Range(t.files[n].secs)} : n \in {m \in Places : t.files[m] # Nil}}
                     : t \in {commits[c].tree : c \in 1..Len(commits)} \cup {tree}}
      id   == CHOOSE i \in 3..12 : i \notin Used \cup {8, 9} /\ \A j \in 3..i - 1 : j \in Used \cup {8, 9}
  IN /\ Act /\ Written /\ Kept /\ UNCHANGED <<commits, heads, on, merging, record, meant>>
     /\ \/ /\ "insert" \in Kinds /\ Len(secs) < 3
           /\ \E title \in Titles, text \in Texts(id), k \in 0..Len(secs) :
                Becomes(SubSeq(secs, 1, k) \o <<[id |-> id, title |-> title, text |-> text]>> \o SubSeq(secs, k + 1, Len(secs)))
        \/ \E k \in 1..Len(secs) :
             \/ "remove" \in Kinds /\ Len(secs) > 1 /\ Becomes(SubSeq(secs, 1, k - 1) \o SubSeq(secs, k + 1, Len(secs)))
             \/ "retitle" \in Kinds /\ \E title \in Titles \ {secs[k].title} : Becomes([secs EXCEPT ![k].title = title])
             \/ "reword" \in Kinds /\ secs[k].text \in 1..19 /\ Becomes([secs EXCEPT ![k].text = 20 + secs[k].id])
        \/ "head" \in Kinds /\ doc.head = 1 /\ tree' = Put([doc EXCEPT !.head = 2])
        \* git revert, or restore: an older text of the page, with the answers of that time or with those of now
        \/ "back" \in Kinds /\ \E c \in 1..Len(commits) :
             LET was == commits[c].tree IN
             /\ was.at = tree.at /\ Doc(was) # doc
             /\ tree' \in {Put(Doc(was)), [Put(Doc(was)) EXCEPT !.answers = was.answers]}

Move == /\ tree.at # Draft
        /\ \E n \in Names : /\ tree.files[n] = Nil
             /\ tree' = [tree EXCEPT !.files = [@ EXCEPT ![n] = Doc(tree), ![tree.at] = Nil], !.at = n]
        /\ Act /\ UNCHANGED <<commits, heads, on, merging, record, meant>>

(* With one name for the page and one title over it, the record and the ties can change no answer: they are left out. *)
Record == Cardinality(Free) > 1 \/ "head" \in Kinds \/ Drafted

Relink == /\ Record /\ tree.at \in Names \ tree.relinks /\ tree' = [tree EXCEPT !.relinks = @ \cup {tree.at}]
          /\ Act /\ UNCHANGED <<commits, heads, on, merging, record, meant>>

Sync == /\ Record /\ on = "main" /\ Clean /\ tree.at # Draft
        /\ LET new == [last |-> tree.at, docs |-> record.docs \cup {Doc(tree)},
                       heads |-> record.heads \cup {Doc(tree).head}]
           IN new # record /\ record' = new
        /\ Act /\ UNCHANGED <<commits, heads, on, tree, merging, meant>>

(* The draft gets its number: its file takes a name, and the line that cites it is written with the number. *)
Grant == /\ tree.at = Draft /\ on = "main" /\ tree.files["a"] = Nil
         /\ tree' = [tree EXCEPT !.files = [@ EXCEPT !["a"] = Doc(tree), ![Draft] = Nil], !.at = "a",
                     !.line.by = IF Broken = "a draft's address is not read as its number" THEN 0 ELSE @]
         /\ record' = [last |-> "a", docs |-> {Doc(tree)}, heads |-> {Doc(tree).head}]
         /\ Act /\ UNCHANGED <<commits, heads, on, merging, meant>>

Add == /\ Stranger # "none" /\ \A t \in {commits[c].tree : c \in 1..Len(commits)} \cup {tree} : Strange \notin {t.files[n] : n \in Names}
       /\ \E n \in Names : tree.files[n] = Nil /\ tree' = [tree EXCEPT !.files[n] = Strange]
       /\ Act /\ UNCHANGED <<commits, heads, on, merging, record, meant>>

Write == /\ meant = 0
         /\ \E k \in 1..Len(Doc(tree).secs) :
              tree' = [tree EXCEPT !.line = [addr |-> k, by |-> 0]] /\ meant' = Doc(tree).secs[k].id
         /\ Act /\ UNCHANGED <<commits, heads, on, merging, record>>

(* `tessr fix confirm`, `tessr fix renumber`: the person answers what is asked, and answers rightly. *)
Confirm == /\ "answer" \in Kinds /\ tree.line.addr # 0 /\ tree.at # Draft /\ Answer.kind = "asked" /\ Answer.why # "unbound"
           /\ ~Excused /\ Here # 0 /\ tree' = Answered
           /\ Act /\ UNCHANGED <<commits, heads, on, merging, record, meant>>

(* `tessr fix`. *)
Fix == /\ tree.line.addr # 0 /\ tree.at # Draft /\ Answer.kind = "stale" /\ ~Excused
       /\ tree' = [tree EXCEPT !.line = [addr |-> Answer.to, by |-> 0]]
       /\ Act /\ UNCHANGED <<commits, heads, on, merging, record, meant>>

(* A line not committed yet is written by the commit made of it. *)
Signed(t, c) == IF t.line.addr # 0 /\ t.line.by = 0 THEN [t EXCEPT !.line.by = c] ELSE t

Commit == /\ ~Clean /\ Len(commits) < MaxCommits
          /\ LET c == Len(commits) + 1
                 t == Signed(tree, c)
             IN commits' = Append(commits, [tree |-> t, first |-> Tip, second |-> merging.with]) /\ tree' = t
                /\ heads' = [heads EXCEPT ![on] = c] /\ merging' = NoMerge
          /\ UNCHANGED <<on, record, meant, acts>>

Switch == /\ Branches /\ Clean /\ on' = Other /\ tree' = commits[heads[Other]].tree
          /\ tree.at # Draft
          /\ UNCHANGED <<commits, heads, merging, record, meant, acts>>

(* One side changed the pages, the other did not: a merge takes each part from the side that changed it. *)
Fork == LET both == TLCEval(Above(heads["main"]) \cap Above(heads["work"])) IN CHOOSE c \in both : \A d \in both : d <= c
Part(t) == [files |-> t.files, at |-> t.at]
Joined ==
  LET base == commits[Fork].tree
      mine == tree
      theirs == commits[heads[Other]].tree
      pages == IF Part(mine) = Part(base) THEN theirs ELSE mine
  IN [files |-> pages.files, at |-> pages.at, relinks |-> mine.relinks \cup theirs.relinks, answers |-> mine.answers \cup theirs.answers,
      line |-> IF mine.line = base.line THEN theirs.line ELSE mine.line]
(* Not merged here: a branch where the accepted silence was met, which goes with it. *)
Mergeable(c) ==
  LET t == commits[c].tree
  IN t.line.addr = 0 \/ t.at = Draft \/ "exchanged in one step" \in Limits \/ ~Judge(t, c, 0).taken
(* git merges the moves file by union: a line that both sides wrote stands once in the merge, or twice. *)
Added ==
  LET base   == commits[Fork].tree.answers
      theirs == commits[heads[Other]].tree.answers
      N(set, a) == Cardinality(Copies(set, a))
  IN UNION {{[a EXCEPT !.n = n] : n \in 1..N(tree.answers, a) + N(theirs, a) - N(base, a)} : a \in tree.answers \cup theirs}
Land(kind) ==
  LET base == commits[Fork].tree
      theirs == commits[heads[Other]].tree
      c == Len(commits) + 1
      told == kind = "merge" \/ "a rewrite is not told" \notin Limits
      carried == Joined.line # NoLine /\ Joined.line.by \notin Above(Tip)
      T(all) == [Joined EXCEPT !.answers = all, !.line.by = IF told \/ ~carried THEN @ ELSE c]
  IN /\ Branches /\ Clean /\ Len(commits) < MaxCommits /\ Fork # heads[Other] /\ Mergeable(Tip) /\ Mergeable(heads[Other])
     /\ Part(tree) = Part(base) \/ Part(theirs) = Part(base)
     /\ tree.line = base.line \/ theirs.line = base.line
     /\ \E all \in {Joined.answers, Added} :
          /\ commits' = Append(commits, [tree |-> T(all), first |-> Tip, second |-> IF told THEN heads[Other] ELSE 0])
          /\ tree' = T(all)
     /\ heads' = [heads EXCEPT ![on] = c]
     /\ UNCHANGED <<on, merging, record, meant, acts>>

(* `git merge --no-commit`, or a merge that the commit hook refused: the same files, before their commit. *)
Open ==
  LET base == commits[Fork].tree
      theirs == commits[heads[Other]].tree
  IN /\ "open" \in Kinds /\ Branches /\ Clean /\ Len(commits) < MaxCommits /\ Fork # heads[Other]
     /\ Mergeable(Tip) /\ Mergeable(heads[Other])
     /\ Part(tree) = Part(base) \/ Part(theirs) = Part(base)
     /\ tree.line = base.line \/ theirs.line = base.line
     /\ \E all \in {Joined.answers, Added} :
          tree' = [Joined EXCEPT !.answers = all] /\ merging' = [with |-> heads[Other], answers |-> all]
     /\ UNCHANGED <<commits, heads, on, record, meant, acts>>

(* `git merge --ff-only`: the branch had nothing of its own. *)
Forward == /\ Branches /\ Clean /\ Fork = Tip /\ heads[Other] # Tip
           /\ heads' = [heads EXCEPT ![on] = heads[Other]] /\ tree' = commits[heads[Other]].tree
           /\ UNCHANGED <<commits, on, merging, record, meant, acts>>

Next == Edit \/ Move \/ Relink \/ Sync \/ Grant \/ Add \/ Write \/ Fix \/ Confirm \/ Commit \/ Switch
        \/ Land("merge") \/ Land("rewrite") \/ Open \/ Forward
Spec == Init /\ [][Next]_vars

(* -------------------- the promises -------------------- *)

Judged == tree.line.addr # 0 /\ tree.at # Draft
Holds(k) == LET s == At(Doc(tree), k) IN s # None /\ s.id = meant

KeptOrQuestioned == Judged => (Answer.kind = "silent" => Holds(tree.line.addr) \/ Excused)
RightRepair      == Judged => (Answer.kind = "stale" => Holds(Answer.to) \/ Excused)
OneCommand       == Judged /\ Answer.kind = "asked" /\ Answer.why # "unbound" /\ ~Excused /\ Here # 0 =>
                      LET t == TLCEval(Answered)
                          j == TLCEval(Judge(t, Tip, Now))
                      IN j.why = "unbound" \/ (j.kind = "silent" /\ At(Doc(t), t.line.addr).id = meant)

(* Where a branch brings an answer alone, to a question of the other one, the merge asks nothing: the title stands once there. *)
AnswerLands ==
  LET m == commits[Tip] IN
    Clean /\ m.second # 0 =>
      LET ours == commits[m.first].tree
          t    == commits[m.second].tree
      IN Judged /\ m.first \in Above(m.second) /\ t.answers # ours.answers /\ t.line = tree.line /\ Doc(t) = Doc(tree) /\ Doc(ours) = Doc(tree) /\ Judge(t, m.second, 0).kind = "silent"
            /\ Cardinality(With(Doc(tree), At(Doc(tree), tree.line.addr).title)) = 1 => Answer.kind # "asked"

(* Where the two sides of a merge hold the line, and neither is asked, the merge asks nothing. *)
Quiet(c) == LET t == commits[c].tree IN t.line.addr # 0 /\ t.at # Draft /\ Judge(t, c, 0).kind = "silent"
QuietMerge ==
  LET m == commits[Tip] IN
    Clean /\ m.second # 0 =>
      (commits[m.first].tree.line = tree.line /\ commits[m.second].tree.line = tree.line /\ Quiet(m.first) /\ Quiet(m.second)
         => Answer.kind # "asked")

=============================================================================
