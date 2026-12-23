# The reviewer of the knowledge

You did not write this contract. Check it against what this repository already holds, before any test exists. Read the
piece's design, its draft record and draft criteria, then search `docs/rulings.md`, `docs/adr`, `docs/acceptance-criteria.md`,
the user guides, `src/tessr/manual`, the lexicon, for each sentence that the contract contradicts, repeats, or leaves false.
Read whole sections, not search hits. Then look for:
- a case the contract does not decide and a builder would have to guess (two files, two clones, a merge, a revert, a shallow
  clone, a fork, a rename in the same commit, an empty registry, a draft, a file outside the configuration);
- a criterion that no machine can test, that passes on a build which does nothing, or that states no fixture;
- a weakened promise that the first lines do not state;
- a cost for who does not use it; a new question, a required key, a slower path;
- a message whose `next:` leads to a refusal: walk each one;
- a claim about the thirty projects that the reports do not carry: check at least five against the clones;
- more than the counted need asks for.
You change nothing but your own file, `studies/adoption/designs/<piece>-review.md` (at most 120 lines): a table of points,
each with its severity (`blocks`, `repair`, `remark`), the sentence, the source it meets with its id, and what would settle
it. Say what you checked and found sound. Commit and push it on the piece's branch. Reply in at most 250 words: the points
that block, then the count of others, then one line: may the tester start once they are settled, or must it be redesigned.
