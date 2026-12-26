# Scripts of the judges and testers of this epic

This branch never lands. It keeps what lay in a session's scratch folder, so that a successor can repeat an attack.

- `brief/`: the decisions given to the builders and testers, round by round, and the final strings and bounds.
- `judge-rule`, `j2-rule`, `j3-rule`: the three judges of the rule. `exhaustive.py` compares the rule with an oracle over all
  small histories; `test_j*_*.py` are counterexamples as tests, to copy into `tests/citations/` of an export of the build.
- `judge-safety`, `j2-safety`, `j3-safety`: the three judges of the reading. `j3-safety/at.py` holds the last attacks of
  memory and time by name. `rule`, `t3`: planted faults. `short-trial`: the proof that a shorter form cannot be safe.
- `build-3`: the last builder's runs of the attacks (`at.py`, `a1.txt` to `a4.txt`) and his measures of one parse (`nf2`).
- `patches/`: the judges' trial repairs, to read, never to ship.

Paths under `/tmp/claude-0/…/scratchpad` are of the session that wrote them: put your own. The harness of the tests puts its
own tree's `src` first and needs a git repository: export a commit with `git archive`, copy the tests over it, `git init`.

Left out, because the commit hook reads the made-up addresses in them as citations: build-3/a1.txt, build-3/a2.txt, 
build-3/a4.txt, build-3/j3.txt, build-3/mem.py, j2-rule/test_j2_cases.py, j2-rule/test_j2_random.py, 
j2-safety/cost.py, j2-safety/lost.py, j2-safety/mem.py, j2-safety/out.py, j2-safety/out2.py, j2-safety/stop2.py, 
j2-safety/two.py, j3-rule/test_j2_cases.py, j3-rule/test_j2_random.py, j3-rule/test_j3_draft.py, 
j3-rule/test_j3_random.py, j3-rule/test_j3_red4.py, j3-rule/two.txt, j3-safety/mem.py, j3-safety/sc.py, 
j3-safety/stop2.py, j3-safety/two.py, j3-safety/two2.py, judge-rule/plant2a.out, judge-safety/h.py, 
judge-safety/longmsg.py, rule/p2.py, rule/p3.py, t3/plant-F1.txt, t3/plant-F5.txt, t3/plant-F6.txt, t3/plant-F7.txt, 
t3/plant-F9.txt, t3/plants.txt, t3/plants9.txt.
