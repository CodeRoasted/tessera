# A measure of the rule that proves a foreign rewrite

This branch never lands. It counts, over random histories of a project `pub`, the wrong rewrites that a rule lets
through and the right ones that it loses. The rule is section 2.6.1 of ADR-33 as `origin/contract/foreign-history` holds
it on 2026-12-25.

## Run it

Python 3.12, no other package. Each run takes a minute or less on two processes.

```
python3 sim/selftest.py
python3 sim/run.py rule|search|slide|kinds|drawn [histories per world] [seed]
```

| File | Holds |
|---|---|
| `model.py` | the histories, the act weights (`BASE` and the mixes), the true identity `uid` of each section |
| `offer.py` | the offered rewrite: the product's own `Trail` over a fake view |
| `rules.py` | the rule written from its text, the oracles, the candidates |
| `run.py` | the tables |
| `selftest.py` | the offer against the product's `section_move`; 22 histories by hand, each with its verdicts |

## What the numbers mean

- **A world** is one mix of acts with one kind of title. `four`: every title is one of four. `real`: 8 % are, the others
  are never used twice. `drawn` draws 60 worlds at random, titles included, which nobody chose.
- **A citation** is an address drawn from a commit that was a tip of `pub`: up to 14 in one history, duplicates removed.
- **offered**: the citations whose section is gone and that the lines alone would rewrite, wrong or right by `uid`.
- **A cell** `68 (59) /  239 31.5%`: 68 wrong rewrites let through, in 59 histories; 239 right ones lost, 31.5 % of the
  right ones. Citations of one history are not independent: read the histories before you trust a difference.
- **avoidable**: the right ones lost although one true section ever stood at the address. The others no rule of this
  kind can save, since the time of the citation is unknown.
- **-/+**: in how many worlds a rule does better, and in how many worse, than the rule of the record.
- **oracle at the source** asks for one true section at the cited address, **at both ends** that it be the target's too.

## The candidates

| Name | Adds to the rule |
|---|---|
| E | two versions of the address with one title and one body, not empty, are one section wherever they stand in the history |
| W | step 2 cuts only between the two commits where its line acts |
| B | step 2 cuts too where a line brought to the address what now stands there |
| S | two sections where the title and body now at the address stood at another address of the document in the parent |
| S' | two sections where the parent's title and body stand at another address of the document in the child |
| P | a parent of the commit that added the line held the title and body it names |
| A | one section ever stood at the target |
| T | the tip's section at the target is joined to one that stood at the address |
| L | in place of the rule: every version at the address and the tip's version at the target are one section, joined by the steps with E, W and B at each address, and from address to address by the lines, in the commit that makes the move |
| K | L read with the Moves file of the tip alone |

## Where the model differs from a real history

- It judges once, at the end. A real reader fetches often, and mends a citation soon after it breaks.
- No storage or form change, no rename of a document, no retired Entry, no nested section, no address given twice, no
  rewritten or shallow history. The refusals for these are not measured.
- Every recorded line is true. A person who writes a false one is not modelled.
- Bodies are equal or different. No link, no slot, no anchor is read.
- A merge is resolved section by section, as a careful person would. A git merge by lines can do worse.
- A section folded into another, or split in two, has no place in it: a `uid` has one address.
- The weights are guesses. Only the order of the rules, where it holds over many worlds, is a result; the percentages
  are not a forecast.
- The seeds 1 to 6 served to find the candidates. The runs below use seeds that no choice was made on.

## The final runs

### `python3 sim/selftest.py`

```
section_move: 6605 gone addresses, 1368 rewrites offered, no difference
model: one address for each true section in every commit, and the tip reaches every commit
rule, S, S', ESS', LSS': 22 histories by hand
```

### `python3 sim/run.py rule 2500 11`

```
rule, 2500 histories a world, seed 11

titles: four
                                                 calm                stubs                 even              careful             careless             renumber             squashed                slide
citations                                      31,310               33,757               33,700               33,950               33,744               33,662               33,663               33,667
offered: wrong / right                      4 / 1,845          198 /   980          249 / 1,009           50 / 1,828          356 /   759          102 /   526          208 /   560          424 / 1,153
the lines alone                    4 (3) /    0  0.0%198 (147) /    0  0.0%249 (171) /    0  0.0% 50 (45) /    0  0.0%356 (258) /    0  0.0%102 (78) /    0  0.0%208 (158) /    0  0.0%424 (300) /    0  0.0%
the rule                           2 (1) /   12  0.7% 60 (46) /  235 24.0% 77 (55) /  242 24.0% 15 (13) /  124  6.8% 68 (59) /  239 31.5% 18 (16) /  119 22.6% 54 (41) /  235 42.0%112 (84) /  322 27.9%
oracle at the source               3 (2) /    1  0.1% 24 (20) /  246 25.1% 45 (32) /  232 23.0%   9 (7) /   85  4.6% 31 (29) /  208 27.4%   8 (6) /  115 21.9% 47 (32) /  222 39.6% 62 (48) /  326 28.3%
oracle at both ends                0 (0) /    1  0.1%   0 (0) /  246 25.1%   0 (0) /  232 23.0%   0 (0) /   85  4.6%   0 (0) /  208 27.4%   0 (0) /  115 21.9%   0 (0) /  222 39.6%   0 (0) /  326 28.3%
the rule, first parents            3 (2) /   12  0.7% 63 (49) /  227 23.2% 77 (55) /  237 23.5% 15 (13) /  101  5.5% 70 (59) /  237 31.2% 18 (16) /  112 21.3% 55 (41) /  235 42.0%110 (82) /  320 27.8%
without step 1                     2 (1) / 1170 63.4% 21 (13) /  847 86.4% 19 (15) /  920 91.2%   7 (6) / 1514 82.8% 33 (29) /  602 79.3%   9 (7) /  390 74.1% 13 (11) /  501 89.5% 33 (28) /  983 85.3%
without step 2                     3 (2) /    5  0.3% 70 (53) /  218 22.2% 84 (61) /  232 23.0% 18 (16) /   82  4.5% 87 (72) /  226 29.8% 34 (23) /  114 21.7% 63 (46) /  218 38.9%138 (102) /  291 25.2%
without step 3                     2 (1) /  197 10.7% 34 (27) /  350 35.7% 40 (28) /  355 35.2%   7 (5) /  894 48.9% 19 (19) /  377 49.7%   3 (3) /  195 37.1% 36 (23) /  315 56.2% 58 (45) /  495 42.9%
without step 4                     2 (1) /   55  3.0% 55 (42) /  280 28.6% 71 (50) /  283 28.0% 14 (12) /  146  8.0% 65 (56) /  296 39.0% 17 (15) /  131 24.9% 53 (40) /  258 46.1%102 (78) /  355 30.8%
without step 5                     2 (1) /   15  0.8% 57 (45) /  278 28.4% 74 (53) /  273 27.1% 14 (12) /  171  9.4% 65 (56) /  250 32.9% 16 (15) /  122 23.2% 52 (39) /  255 45.5%112 (84) /  327 28.4%
without step 6 (joins)             2 (1) /   11  0.6%143 (103) /  100 10.2%183 (125) /   87  8.6% 27 (25) /   88  4.8%184 (141) /  112 14.8% 47 (39) /   59 11.2%123 (89) /  143 25.5%258 (189) /  181 15.7%
without `same bytes` return        2 (1) /   23  1.2% 58 (44) /  290 29.6% 76 (54) /  287 28.4% 13 (11) /  153  8.4% 65 (56) /  258 34.0% 17 (15) /  132 25.1% 48 (35) /  272 48.6%107 (79) /  338 29.3%
without `a line names it`          2 (1) /   12  0.7% 60 (46) /  235 24.0% 77 (55) /  242 24.0% 15 (13) /  124  6.8% 68 (59) /  239 31.5% 18 (16) /  119 22.6% 55 (42) /  235 42.0%112 (84) /  322 27.9%

titles: real
                                                 calm                stubs                 even              careful             careless             renumber             squashed                slide
citations                                      31,323               33,718               33,674               33,972               33,712               33,632               33,672               33,632
offered: wrong / right                      1 / 1,907          143 / 1,041          179 / 1,051           42 / 1,874          263 /   771           77 /   538          148 /   606          292 / 1,123
the lines alone                    1 (1) /    0  0.0%143 (114) /    0  0.0%179 (135) /    0  0.0% 42 (36) /    0  0.0%263 (194) /    0  0.0% 77 (69) /    0  0.0%148 (120) /    0  0.0%292 (222) /    0  0.0%
the rule                           0 (0) /   32  1.7% 21 (15) /  239 23.0%   7 (7) /  268 25.5%   3 (2) /  128  6.8% 14 (10) /  299 38.8%   1 (1) /  124 23.0%   7 (6) /  279 46.0%   8 (7) /  352 31.3%
oracle at the source               0 (0) /    7  0.4%   3 (3) /  230 22.1%   6 (5) /  213 20.3%   0 (0) /   79  4.2%   5 (4) /  235 30.5%   1 (1) /   88 16.4%  10 (8) /  234 38.6%   1 (1) /  310 27.6%
oracle at both ends                0 (0) /    7  0.4%   0 (0) /  230 22.1%   0 (0) /  213 20.3%   0 (0) /   79  4.2%   0 (0) /  235 30.5%   0 (0) /   88 16.4%   0 (0) /  234 38.6%   0 (0) /  310 27.6%
the rule, first parents            1 (1) /   29  1.5% 21 (15) /  238 22.9%   6 (6) /  261 24.8%   3 (2) /  120  6.4% 14 (10) /  296 38.4%   1 (1) /  118 21.9%   7 (6) /  270 44.6%   9 (8) /  342 30.5%
without step 1                     0 (0) / 1190 62.4% 15 (10) /  910 87.4%   1 (1) /  934 88.9%   2 (1) / 1553 82.9%   6 (5) /  641 83.1%   0 (0) /  417 77.5%   1 (1) /  563 92.9%   4 (3) /  986 87.8%
without step 2                     0 (0) /   18  0.9% 21 (15) /  232 22.3%   7 (7) /  262 24.9%   3 (2) /   94  5.0% 14 (10) /  297 38.5%   1 (1) /  119 22.1%   7 (6) /  272 44.9%   8 (7) /  339 30.2%
without step 3                     0 (0) /  211 11.1%  12 (9) /  310 29.8%   2 (2) /  359 34.2%   0 (0) /  856 45.7%   4 (3) /  428 55.5%   1 (1) /  208 38.7%   5 (4) /  315 52.0%   4 (4) /  511 45.5%
without step 4                     0 (0) /   78  4.1%   9 (6) /  300 28.8%   6 (6) /  294 28.0%   3 (2) /  148  7.9%  12 (8) /  348 45.1%   1 (1) /  127 23.6%   7 (6) /  307 50.7%   3 (3) /  370 32.9%
without step 5                     0 (0) /   39  2.0% 21 (15) /  275 26.4%   7 (7) /  286 27.2%   3 (2) /  167  8.9% 14 (10) /  311 40.3%   1 (1) /  132 24.5%   7 (6) /  300 49.5%   8 (7) /  353 31.4%
without step 6 (joins)             1 (1) /   21  1.1%104 (80) /   95  9.1%123 (91) /   84  8.0% 25 (21) /   73  3.9%140 (101) /  118 15.3% 43 (38) /   74 13.8% 85 (68) /  133 21.9%182 (134) /  158 14.1%
without `same bytes` return        0 (0) /   41  2.1% 18 (13) /  280 26.9%   6 (6) /  301 28.6%   3 (2) /  158  8.4% 14 (10) /  310 40.2%   1 (1) /  136 25.3%   6 (5) /  308 50.8%   8 (7) /  362 32.2%
without `a line names it`          0 (0) /   32  1.7% 21 (15) /  239 23.0%   7 (7) /  268 25.5%   3 (2) /  128  6.8% 14 (10) /  299 38.8%   1 (1) /  124 23.0%  11 (9) /  279 46.0%   8 (7) /  352 31.3%

16 worlds, 534,788 citations, offered 2,736 wrong, 17,571 right
                                 wrong   lost         avoidable  wrong -/+  lost -/+   worlds better on one and worse on none
the lines alone                   2736      0   0.0%          0       0/16      16/0    0
the rule                           467   3249  18.5%        707        0/0       0/0    0
oracle at the source               255   2831  16.1%          0       12/2      14/2   12
oracle at both ends                  0   2831  16.1%          0       15/0      14/2   14
the rule, first parents            473   3155  18.0%        676        2/6      14/0   10
without step 1                     166  14121  80.4%      11333       14/0      0/16    0
without step 2                     558   3019  17.2%        562        0/8      16/0    8
without step 3                     227   6376  36.3%       3583       13/0      0/16    0
without step 4                     420   3776  21.5%       1181       11/0      0/16    0
without step 5                     453   3554  20.2%       1006        6/0      0/16    0
without step 6 (joins)            1670   1537   8.7%        358       0/15      16/0    1
without `same bytes` return        442   3649  20.8%       1047       10/0      0/16    0
without `a line names it`          472   3249  18.5%        707        0/2       0/0    0

24 s
```

### `python3 sim/run.py search 1200 11`

```
search, 1200 histories a world, seed 11

titles: four
                                                 calm                stubs                 even              careful             careless             renumber             squashed                slide
citations                                      15,014               16,218               16,201               16,289               16,183               16,158               16,170               16,163
offered: wrong / right                      0 /   902           78 /   472           90 /   459           18 /   858          175 /   358           47 /   261          107 /   284          184 /   557
the lines alone                    0 (0) /    0  0.0% 78 (60) /    0  0.0% 90 (64) /    0  0.0% 18 (17) /    0  0.0%175 (133) /    0  0.0% 47 (39) /    0  0.0%107 (82) /    0  0.0%184 (130) /    0  0.0%
the rule                           0 (0) /    6  0.7% 18 (14) /  108 22.9% 26 (20) /  100 21.8%   9 (9) /   57  6.6% 32 (27) /  112 31.3% 10 (10) /   61 23.4% 33 (24) /  119 41.9% 45 (34) /  151 27.1%
oracle at the source               0 (0) /    1  0.1%  11 (8) /  119 25.2% 16 (12) /   98 21.4%   4 (4) /   35  4.1% 10 (10) /   99 27.7%   8 (6) /   64 24.5% 28 (18) /  122 43.0% 20 (16) /  156 28.0%
oracle at both ends                0 (0) /    1  0.1%   0 (0) /  119 25.2%   0 (0) /   98 21.4%   0 (0) /   35  4.1%   0 (0) /   99 27.7%   0 (0) /   64 24.5%   0 (0) /  122 43.0%   0 (0) /  156 28.0%
E   rule + equal text returns      0 (0) /    5  0.6% 18 (14) /  106 22.5% 26 (20) /   95 20.7%   9 (9) /   54  6.3% 33 (28) /  110 30.7% 10 (10) /   58 22.2% 33 (24) /  115 40.5% 50 (37) /  135 24.2%
W   rule, step 2 where it acts     0 (0) /    3  0.3% 18 (14) /  108 22.9% 26 (20) /  100 21.8%   9 (9) /   35  4.1% 32 (27) /  112 31.3% 13 (11) /   61 23.4% 33 (24) /  112 39.4% 49 (36) /  148 26.6%
B   rule, step 2 both ways         0 (0) /    6  0.7% 18 (14) /  108 22.9% 24 (18) /  102 22.2%   8 (8) /   60  7.0% 31 (26) /  112 31.3%   9 (9) /   69 26.4% 31 (22) /  124 43.7% 41 (30) /  158 28.4%
P   rule + the line's parent       0 (0) /    6  0.7% 18 (14) /  108 22.9% 26 (20) /  100 21.8%   9 (9) /   57  6.6% 32 (27) /  112 31.3% 10 (10) /   61 23.4% 32 (23) /  123 43.3% 45 (34) /  151 27.1%
A   rule + one at the target       0 (0) /  136 15.1%   5 (3) /  396 83.9%   3 (2) /  382 83.2%   3 (3) /  460 53.6%   6 (6) /  292 81.6%   2 (2) /  225 86.2%   5 (4) /  255 89.8%   5 (4) /  456 81.9%
T   rule + tip's target joined     0 (0) /    6  0.7% 15 (11) /  110 23.3% 21 (17) /  106 23.1%   7 (7) /   58  6.8% 24 (21) /  114 31.8%   6 (6) /   69 26.4% 18 (13) /  125 44.0% 30 (22) /  164 29.4%
ET  E and T                        0 (0) /    5  0.6% 15 (11) /  107 22.7% 21 (17) /   96 20.9%   7 (7) /   55  6.4% 25 (22) /  111 31.0%   6 (6) /   58 22.2% 18 (13) /  118 41.5% 35 (25) /  139 25.0%
L   lineage                        0 (0) /    2  0.2% 15 (11) /  105 22.2% 19 (15) /   97 21.1%   6 (6) /   34  4.0% 24 (21) /  110 30.7%   9 (7) /   62 23.8% 16 (11) /  116 40.8% 35 (24) /  147 26.4%
L, the tip's lines alone           0 (0) /    5  0.6% 14 (11) /  105 22.2% 24 (18) /   95 20.7%   8 (8) /   57  6.6% 31 (26) /  109 30.4%   6 (5) /   67 25.7% 23 (17) /  119 41.9% 38 (28) /  151 27.1%
L, step 2 one way                  0 (0) /    2  0.2% 17 (13) /  103 21.8% 24 (19) /   95 20.7%   8 (8) /   31  3.6% 26 (23) /  110 30.7%  10 (8) /   51 19.5% 19 (14) /  113 39.8% 40 (29) /  134 24.1%
L, step 2 anywhere                 0 (0) /    5  0.6% 13 (10) /  105 22.2% 19 (15) /   98 21.4%   6 (6) /   58  6.8% 24 (21) /  110 30.7%   5 (5) /   66 25.3% 16 (11) /  122 43.0% 33 (23) /  151 27.1%
L, any body in new lines           0 (0) /    2  0.2% 15 (11) /  105 22.2% 19 (15) /   97 21.1%   7 (7) /   33  3.8% 24 (21) /  110 30.7%   9 (7) /   61 23.4% 17 (12) /  113 39.8% 35 (24) /  147 26.4%
L, no equal text                   0 (0) /    3  0.3% 15 (11) /  106 22.5% 19 (15) /  106 23.1%   6 (6) /   34  4.0% 23 (20) /  113 31.6%   9 (7) /   71 27.2% 16 (11) /  120 42.3% 32 (22) /  163 29.3%
L, equal text everywhere           0 (0) /    2  0.2% 15 (11) /  101 21.4% 21 (16) /   97 21.1%   6 (6) /   34  4.0% 24 (21) /  109 30.4%   9 (7) /   62 23.8% 16 (11) /  116 40.8% 36 (25) /  143 25.7%
L, exact copies followed           0 (0) /    2  0.2% 15 (11) /  105 22.2% 19 (15) /   97 21.1%   6 (6) /   34  4.0% 24 (21) /  110 30.7%   9 (7) /   62 23.8% 16 (11) /  116 40.8% 35 (24) /  147 26.4%

titles: real
                                                 calm                stubs                 even              careful             careless             renumber             squashed                slide
citations                                      15,013               16,208               16,161               16,315               16,167               16,158               16,142               16,156
offered: wrong / right                      0 /   910           70 /   501           77 /   482           17 /   939          112 /   396           33 /   258           72 /   248          145 /   553
the lines alone                    0 (0) /    0  0.0% 70 (58) /    0  0.0% 77 (62) /    0  0.0% 17 (16) /    0  0.0%112 (87) /    0  0.0% 33 (30) /    0  0.0% 72 (62) /    0  0.0%145 (102) /    0  0.0%
the rule                           0 (0) /   15  1.6%   9 (8) /  105 21.0%   4 (4) /  132 27.4%   0 (0) /   61  6.5%   8 (5) /  148 37.4%   0 (0) /   57 22.1%   0 (0) /  119 48.0%   8 (7) /  162 29.3%
oracle at the source               0 (0) /    4  0.4%   2 (2) /   96 19.2%   5 (4) /  107 22.2%   0 (0) /   37  3.9%   0 (0) /  126 31.8%   0 (0) /   39 15.1%   2 (2) /   96 38.7%   1 (1) /  147 26.6%
oracle at both ends                0 (0) /    4  0.4%   0 (0) /   96 19.2%   0 (0) /  107 22.2%   0 (0) /   37  3.9%   0 (0) /  126 31.8%   0 (0) /   39 15.1%   0 (0) /   96 38.7%   0 (0) /  147 26.6%
E   rule + equal text returns      0 (0) /   15  1.6%   9 (8) /  101 20.2%   6 (5) /  129 26.8%   0 (0) /   59  6.3%   8 (5) /  148 37.4%   0 (0) /   49 19.0%   1 (1) /  112 45.2%   8 (7) /  151 27.3%
W   rule, step 2 where it acts     0 (0) /    5  0.5%   9 (8) /  100 20.0%   4 (4) /  130 27.0%   0 (0) /   45  4.8%   8 (5) /  148 37.4%   0 (0) /   56 21.7%   0 (0) /  116 46.8%   8 (7) /  156 28.2%
B   rule, step 2 both ways         0 (0) /   15  1.6%   8 (7) /  106 21.2%   4 (4) /  132 27.4%   0 (0) /   62  6.6%   8 (5) /  148 37.4%   0 (0) /   58 22.5%   0 (0) /  119 48.0%   7 (6) /  163 29.5%
P   rule + the line's parent       0 (0) /   15  1.6%   9 (8) /  105 21.0%   4 (4) /  132 27.4%   0 (0) /   61  6.5%   8 (5) /  148 37.4%   0 (0) /   57 22.1%   0 (0) /  121 48.8%   8 (7) /  162 29.3%
A   rule + one at the target       0 (0) /  138 15.2%   1 (1) /  410 81.8%   1 (1) /  400 83.0%   0 (0) /  503 53.6%   1 (1) /  330 83.3%   0 (0) /  235 91.1%   0 (0) /  230 92.7%   3 (3) /  470 85.0%
T   rule + tip's target joined     0 (0) /   15  1.6%   9 (8) /  108 21.6%   4 (4) /  134 27.8%   0 (0) /   65  6.9%   8 (5) /  148 37.4%   0 (0) /   65 25.2%   0 (0) /  128 51.6%   8 (7) /  171 30.9%
ET  E and T                        0 (0) /   15  1.6%   9 (8) /  103 20.6%   6 (5) /  129 26.8%   0 (0) /   60  6.4%   8 (5) /  148 37.4%   0 (0) /   53 20.5%   1 (1) /  117 47.2%   8 (7) /  152 27.5%
L   lineage                        0 (0) /    5  0.5%   8 (7) /  101 20.2%   6 (5) /  127 26.3%   0 (0) /   44  4.7%   8 (5) /  148 37.4%   0 (0) /   45 17.4%   1 (1) /  115 46.4%   7 (6) /  147 26.6%
L, the tip's lines alone           0 (0) /   15  1.6%   8 (7) /  104 20.8%   6 (5) /  128 26.6%   0 (0) /   67  7.1%   8 (5) /  148 37.4%   0 (0) /   54 20.9%   1 (1) /  116 46.8%   7 (6) /  153 27.7%
L, step 2 one way                  0 (0) /    5  0.5%   9 (8) /   99 19.8%   6 (5) /  127 26.3%   0 (0) /   42  4.5%   8 (5) /  148 37.4%   0 (0) /   44 17.1%   1 (1) /  115 46.4%   8 (7) /  146 26.4%
L, step 2 anywhere                 0 (0) /   15  1.6%   8 (7) /  104 20.8%   6 (5) /  129 26.8%   0 (0) /   66  7.0%   8 (5) /  148 37.4%   0 (0) /   54 20.9%   1 (1) /  116 46.8%   7 (6) /  154 27.8%
L, any body in new lines           0 (0) /    5  0.5%   8 (7) /  101 20.2%   6 (5) /  127 26.3%   0 (0) /   44  4.7%   8 (5) /  148 37.4%   0 (0) /   45 17.4%   1 (1) /  113 45.6%   7 (6) /  147 26.6%
L, no equal text                   0 (0) /    5  0.5%   8 (7) /  103 20.6%   4 (4) /  130 27.0%   0 (0) /   47  5.0%   8 (5) /  148 37.4%   0 (0) /   54 20.9%   1 (1) /  121 48.8%   7 (6) /  165 29.8%
L, equal text everywhere           0 (0) /    5  0.5%   8 (7) /  101 20.2%   6 (5) /  127 26.3%   0 (0) /   44  4.7%   8 (5) /  148 37.4%   0 (0) /   43 16.7%   1 (1) /  111 44.8%   7 (6) /  146 26.4%
L, exact copies followed           0 (0) /    5  0.5%   8 (7) /  101 20.2%   6 (5) /  127 26.3%   0 (0) /   44  4.7%   8 (5) /  148 37.4%   0 (0) /   45 17.4%   1 (1) /  115 46.4%   7 (6) /  146 26.4%

16 worlds, 256,716 citations, offered 1,225 wrong, 8,438 right
                                 wrong   lost         avoidable  wrong -/+  lost -/+   worlds better on one and worse on none
the lines alone                   1225      0   0.0%          0       0/14      16/0    2
the rule                           202   1513  17.9%        296        0/0       0/0    0
oracle at the source               107   1346  16.0%          0       10/2      12/4   10
oracle at both ends                  0   1346  16.0%          0       11/0      12/4   12
E   rule + equal text returns      211   1442  17.1%        235        0/4      14/0   10
W   rule, step 2 where it acts     209   1435  17.0%        225        0/2      11/0   10
B   rule, step 2 both ways         189   1542  18.3%        300        8/0       0/9    1
P   rule + the line's parent       201   1519  18.0%        300        1/0       0/2    0
A   rule + one at the target        35   5318  63.0%       3996       11/0      0/16    0
T   rule + tip's target joined     150   1586  18.8%        367        7/0      0/13    0
ET  E and T                        159   1466  17.4%        257        7/2      14/0   12
L   lineage                        154   1405  16.7%        181        9/2      14/1   12
L, the tip's lines alone           174   1493  17.7%        274        9/2       9/2   10
L, step 2 one way                  176   1365  16.2%        167        6/2      15/0   13
L, step 2 anywhere                 146   1501  17.8%        272        9/2       9/4    8
L, any body in new lines           156   1398  16.6%        178        9/2      14/0   13
L, no equal text                   148   1489  17.6%        262        9/1       8/7    8
L, equal text everywhere           157   1389  16.5%        171        9/2      14/1   12
L, exact copies followed           154   1404  16.6%        180        9/2      14/1   12

58 s
```

### `python3 sim/run.py slide 1500 11`

```
slide, 1500 histories a world, seed 11

titles: four
                                                 calm                stubs                 even              careful             careless             renumber             squashed                slide
citations                                      18,779               20,251               20,237               20,359               20,231               20,189               20,190               20,206
offered: wrong / right                      0 / 1,104          108 /   582          128 /   576           24 / 1,076          231 /   435           66 /   329          122 /   360          232 /   700
the lines alone                    0 (0) /    0  0.0%108 (83) /    0  0.0%128 (90) /    0  0.0% 24 (21) /    0  0.0%231 (167) /    0  0.0% 66 (50) /    0  0.0%122 (94) /    0  0.0%232 (166) /    0  0.0%
the rule                           0 (0) /    9  0.8% 31 (23) /  136 23.4% 40 (29) /  136 23.6% 11 (10) /   66  6.1% 44 (37) /  138 31.7% 11 (11) /   78 23.7% 37 (28) /  149 41.4% 58 (43) /  186 26.6%
oracle at the source               0 (0) /    1  0.1% 16 (12) /  145 24.9% 24 (18) /  128 22.2%   6 (5) /   41  3.8% 18 (17) /  122 28.0%   8 (6) /   79 24.0% 31 (21) /  145 40.3% 30 (22) /  194 27.7%
oracle at both ends                0 (0) /    1  0.1%   0 (0) /  145 24.9%   0 (0) /  128 22.2%   0 (0) /   41  3.8%   0 (0) /  122 28.0%   0 (0) /   79 24.0%   0 (0) /  145 40.3%   0 (0) /  194 27.7%
S   rule + slid in                 0 (0) /    9  0.8% 24 (19) /  153 26.3% 33 (24) /  138 24.0%   9 (8) /   74  6.9% 34 (29) /  142 32.6%   8 (8) /   86 26.1% 35 (26) /  155 43.1% 37 (28) /  201 28.7%
S'  rule + slid out                0 (0) /    9  0.8% 28 (21) /  155 26.6% 34 (25) /  139 24.1%   9 (8) /   72  6.7% 37 (32) /  140 32.2%   9 (9) /   78 23.7% 34 (25) /  155 43.1% 49 (37) /  197 28.1%
SS' both                           0 (0) /    9  0.8% 24 (19) /  157 27.0% 32 (23) /  141 24.5%   8 (7) /   74  6.9% 33 (28) /  144 33.1%   7 (7) /   86 26.1% 33 (24) /  160 44.4% 35 (26) /  208 29.7%
ESS' both, equal text returns      0 (0) /    8  0.7% 24 (19) /  155 26.6% 32 (23) /  136 23.6%   8 (7) /   71  6.6% 34 (29) /  143 32.9%   7 (7) /   81 24.6% 33 (24) /  153 42.5% 36 (27) /  196 28.0%
L   lineage                        0 (0) /    2  0.2% 22 (16) /  131 22.5% 27 (20) /  133 23.1%   6 (6) /   40  3.7% 33 (28) /  136 31.3%  10 (8) /   77 23.4% 18 (13) /  145 40.3% 42 (29) /  181 25.9%
LS  L and S                        0 (0) /    2  0.2% 16 (13) /  148 25.4% 23 (18) /  134 23.3%   5 (5) /   45  4.2% 19 (16) /  141 32.4%   7 (5) /   78 23.7% 14 (11) /  148 41.1% 16 (12) /  198 28.3%
LS' L and S'                       0 (0) /    2  0.2% 16 (13) /  151 25.9% 16 (12) /  136 23.6%   4 (4) /   45  4.2% 22 (19) /  139 32.0%   7 (5) /   77 23.4%  12 (9) /  154 42.8% 23 (17) /  195 27.9%
LSS' L, S and S'                   0 (0) /    2  0.2% 16 (13) /  156 26.8% 16 (12) /  137 23.8%   4 (4) /   45  4.2% 18 (15) /  143 32.9%   6 (4) /   78 23.7%  12 (9) /  156 43.3%   9 (8) /  205 29.3%
KSS' the same, the tip's lines     0 (0) /    8  0.7% 17 (15) /  156 26.8% 21 (15) /  135 23.4%   9 (8) /   72  6.7% 26 (21) /  144 33.1%   3 (3) /   86 26.1% 19 (15) /  156 43.3% 16 (15) /  209 29.9%

titles: real
                                                 calm                stubs                 even              careful             careless             renumber             squashed                slide
citations                                      18,762               20,249               20,172               20,369               20,220               20,199               20,168               20,203
offered: wrong / right                      1 / 1,158           84 /   604          100 /   613           23 / 1,162          152 /   469           46 /   323           93 /   338          181 /   694
the lines alone                    1 (1) /    0  0.0% 84 (71) /    0  0.0%100 (75) /    0  0.0% 23 (21) /    0  0.0%152 (114) /    0  0.0% 46 (42) /    0  0.0% 93 (78) /    0  0.0%181 (131) /    0  0.0%
the rule                           0 (0) /   20  1.7%  10 (9) /  137 22.7%   4 (4) /  158 25.8%   1 (1) /   75  6.5%   8 (5) /  182 38.8%   0 (0) /   74 22.9%   1 (1) /  163 48.2%   8 (7) /  219 31.6%
oracle at the source               0 (0) /    6  0.5%   3 (3) /  128 21.2%   5 (4) /  126 20.6%   0 (0) /   43  3.7%   0 (0) /  147 31.3%   0 (0) /   51 15.8%   3 (3) /  127 37.6%   1 (1) /  194 28.0%
oracle at both ends                0 (0) /    6  0.5%   0 (0) /  128 21.2%   0 (0) /  126 20.6%   0 (0) /   43  3.7%   0 (0) /  147 31.3%   0 (0) /   51 15.8%   0 (0) /  127 37.6%   0 (0) /  194 28.0%
S   rule + slid in                 0 (0) /   20  1.7%   9 (8) /  138 22.8%   4 (4) /  158 25.8%   1 (1) /   75  6.5%   8 (5) /  182 38.8%   0 (0) /   74 22.9%   1 (1) /  163 48.2%   6 (5) /  221 31.8%
S'  rule + slid out                0 (0) /   20  1.7%   9 (8) /  138 22.8%   4 (4) /  158 25.8%   1 (1) /   75  6.5%   8 (5) /  182 38.8%   0 (0) /   74 22.9%   1 (1) /  163 48.2%   8 (7) /  219 31.6%
SS' both                           0 (0) /   20  1.7%   9 (8) /  139 23.0%   4 (4) /  158 25.8%   1 (1) /   75  6.5%   8 (5) /  182 38.8%   0 (0) /   74 22.9%   1 (1) /  163 48.2%   6 (5) /  221 31.8%
ESS' both, equal text returns      0 (0) /   20  1.7%   9 (8) /  137 22.7%   6 (5) /  155 25.3%   1 (1) /   72  6.2%   8 (5) /  181 38.6%   0 (0) /   65 20.1%   2 (2) /  155 45.9%   6 (5) /  209 30.1%
L   lineage                        0 (0) /    8  0.7%   9 (8) /  133 22.0%   6 (5) /  153 25.0%   1 (1) /   52  4.5%   8 (5) /  180 38.4%   1 (1) /   59 18.3%   2 (2) /  156 46.2%   7 (6) /  201 29.0%
LS  L and S                        0 (0) /    9  0.8%   8 (7) /  133 22.0%   6 (5) /  153 25.0%   1 (1) /   52  4.5%   8 (5) /  180 38.4%   1 (1) /   59 18.3%   2 (2) /  156 46.2%   5 (4) /  203 29.3%
LS' L and S'                       0 (0) /    8  0.7%   8 (7) /  136 22.5%   6 (5) /  153 25.0%   1 (1) /   52  4.5%   8 (5) /  180 38.4%   1 (1) /   59 18.3%   2 (2) /  156 46.2%   7 (6) /  201 29.0%
LSS' L, S and S'                   0 (0) /    9  0.8%   8 (7) /  136 22.5%   6 (5) /  153 25.0%   1 (1) /   52  4.5%   8 (5) /  180 38.4%   1 (1) /   59 18.3%   2 (2) /  156 46.2%   5 (4) /  203 29.3%
KSS' the same, the tip's lines     0 (0) /   21  1.8%   8 (7) /  139 23.0%   6 (5) /  154 25.1%   1 (1) /   81  7.0%   8 (5) /  181 38.6%   1 (1) /   71 22.0%   1 (1) /  160 47.3%   5 (4) /  212 30.5%

16 worlds, 320,784 citations, offered 1,591 wrong, 10,523 right
                                 wrong   lost         avoidable  wrong -/+  lost -/+   worlds better on one and worse on none
the lines alone                   1591      0   0.0%          0       0/15      16/0    1
the rule                           264   1926  18.3%        406        0/0       0/0    0
oracle at the source               145   1677  15.9%          0       11/2      13/3   11
oracle at both ends                  0   1677  15.9%          0       13/0      13/3   13
S   rule + slid in                 209   1989  18.9%        411        9/0       0/9    0
S'  rule + slid out                231   1974  18.8%        411        8/0       0/7    1
SS' both                           201   2011  19.1%        415        9/0       0/9    0
ESS' both, equal text returns      206   1937  18.4%        342        9/2       7/6    7
L   lineage                        192   1787  17.0%        256        9/3      16/0   13
LS  L and S                        131   1839  17.5%        263        9/3      12/3   10
LS' L and S'                       133   1844  17.5%        266        9/3      11/4    9
LSS' L, S and S'                   112   1870  17.8%        272        9/3      10/5    8
KSS' the same, the tip's lines     141   1985  18.9%        395        9/2       7/9    5

45 s
```

### `python3 sim/run.py kinds 4000 11`

```
kinds, 4000 histories a world, seed 11
                                                  the rule         S        S'       SS'      LSS'
at the source: joined some other way                    23        16        17        12        21
at the target: another section stands there            371       369       370       368       145
step 1: slid and edited at once                          0         3         0         3         3
step 1: slid, its text unchanged                         4         4         3         3         4
step 1: written new                                      3         3         3         3         3
step 3: came from another document                      39        38        37        36        35
step 3: slid and edited at once                          2         3         2         3         3
step 3: slid, its text unchanged                       108         0        57         0         0
step 3: written new                                    145       135       108       105       109
step 4: came from another document                      14        12        14        12         5
step 4: slid, its text unchanged                        14         0        10         0         0
step 4: written new                                      3         3         1         1         1
step 5: came from another document                       1         1         1         1         0

54 s
```

### `python3 sim/run.py drawn 150 11`

```
drawn, 150 histories a world, seed 11

60 worlds, 115,035 citations, offered 331 wrong, 2,089 right
                                 wrong   lost         avoidable  wrong -/+  lost -/+   worlds better on one and worse on none
the lines alone                    331      0   0.0%          0       0/52      51/0    2
the rule                            38    506  24.2%        103        0/0       0/0    0
oracle at the source                36    413  19.8%          0        7/8      23/3   22
oracle at both ends                  0    413  19.8%          0       13/0      23/3   30
S   rule + slid in                  31    508  24.3%        103        3/0       0/2    2
S'  rule + slid out                 36    509  24.4%        103        2/0       0/3    2
SS' both                            30    511  24.5%        103        4/0       0/4    3
ESS' both, equal text returns       30    494  23.6%         86        4/0       8/3   10
L   lineage                         27    490  23.5%         85        6/1      12/6   16
LS  L and S                         19    491  23.5%         85        9/0      12/7   18
LS' L and S'                        24    492  23.6%         85        8/0      12/7   15
LSS' L, S and S'                    18    493  23.6%         85       10/0      12/8   17
KSS' the same, the tip's lines      24    505  24.2%         98        8/0       6/7   11
E   rule + equal text returns       38    489  23.4%         86        0/0       9/0    9
W   rule, step 2 where it acts      39    491  23.5%         88        0/1       9/0    9
B   rule, step 2 both ways          35    509  24.4%        103        1/0       0/3    0
T   rule + tip's target joined      26    525  25.1%        122        6/0      0/11    5

26 s
```

### `python3 sim/run.py drawn 150 12`

```
drawn, 150 histories a world, seed 12

60 worlds, 112,328 citations, offered 240 wrong, 1,577 right
                                 wrong   lost         avoidable  wrong -/+  lost -/+   worlds better on one and worse on none
the lines alone                    240      0   0.0%          0       0/41      46/0    8
the rule                            34    310  19.7%         76        0/0       0/0    0
oracle at the source                27    258  16.4%          0        5/4      20/7   22
oracle at both ends                  0    258  16.4%          0       10/0      20/7   25
S   rule + slid in                  28    315  20.0%         76        4/0       0/2    3
S'  rule + slid out                 29    317  20.1%         76        3/0       0/5    2
SS' both                            26    319  20.2%         76        4/0       0/5    3
ESS' both, equal text returns       26    299  19.0%         56        4/0       8/4   10
L   lineage                         29    284  18.0%         48        4/0      14/4   15
LS  L and S                         24    288  18.3%         48        5/0      14/4   16
LS' L and S'                        23    291  18.5%         48        5/0      14/6   16
LSS' L, S and S'                    21    291  18.5%         48        5/0      14/6   16
KSS' the same, the tip's lines      22    303  19.2%         62        5/0       8/8   11
E   rule + equal text returns       34    289  18.3%         56        0/0       9/0    9
W   rule, step 2 where it acts      35    298  18.9%         64        0/1       5/0    5
B   rule, step 2 both ways          33    314  19.9%         77        1/0       0/3    0
T   rule + tip's target joined      30    324  20.5%         88        3/0      0/10    3

16 s
```

### `python3 sim/run.py drawn 150 13`

```
drawn, 150 histories a world, seed 13

60 worlds, 115,073 citations, offered 393 wrong, 2,030 right
                                 wrong   lost         avoidable  wrong -/+  lost -/+   worlds better on one and worse on none
the lines alone                    393      0   0.0%          0       0/48      53/0    8
the rule                            50    479  23.6%        104        0/0       0/0    0
oracle at the source                47    386  19.0%          0        7/6      26/3   24
oracle at both ends                  0    386  19.0%          0       19/0      26/3   34
S   rule + slid in                  46    480  23.6%        104        3/0       0/1    3
S'  rule + slid out                 45    481  23.7%        105        2/0       0/2    1
SS' both                            41    481  23.7%        105        5/0       0/2    4
ESS' both, equal text returns       41    451  22.2%         75        5/0      15/1   17
L   lineage                         33    451  22.2%         77        9/1      14/3   20
LS  L and S                         29    452  22.3%         77       11/1      14/3   22
LS' L and S'                        25    453  22.3%         78       11/1      14/4   21
LSS' L, S and S'                    24    453  22.3%         78       12/1      14/4   22
KSS' the same, the tip's lines      28    462  22.8%         88       10/0      13/6   17
E   rule + equal text returns       50    449  22.1%         74        0/0      15/0   15
W   rule, step 2 where it acts      50    470  23.2%         96        0/0       5/0    5
B   rule, step 2 both ways          47    481  23.7%        106        2/0       0/1    1
T   rule + tip's target joined      35    508  25.0%        132        9/0      0/14    7

25 s
```

### `python3 sim/run.py drawn 150 14`

```
drawn, 150 histories a world, seed 14

60 worlds, 114,482 citations, offered 409 wrong, 1,730 right
                                 wrong   lost         avoidable  wrong -/+  lost -/+   worlds better on one and worse on none
the lines alone                    409      0   0.0%          0       0/48      52/0    5
the rule                            64    441  25.5%        111        0/0       0/0    0
oracle at the source                47    358  20.7%          0       12/3      28/6   29
oracle at both ends                  0    358  20.7%          0       23/0      28/6   34
S   rule + slid in                  50    454  26.2%        111        8/0       0/7    4
S'  rule + slid out                 60    444  25.7%        111        1/0       0/2    1
SS' both                            50    454  26.2%        111        8/0       0/7    4
ESS' both, equal text returns       50    434  25.1%         91        8/0      12/6   14
L   lineage                         32    430  24.9%         98       13/0      13/7   20
LS  L and S                         21    441  25.5%         98       17/0      12/9   21
LS' L and S'                        25    438  25.3%         98       15/0      12/8   20
LSS' L, S and S'                    21    441  25.5%         98       17/0      12/9   21
KSS' the same, the tip's lines      30    439  25.4%        104       16/0      13/9   22
E   rule + equal text returns       64    421  24.3%         91        0/0      13/0   13
W   rule, step 2 where it acts      64    433  25.0%        107        0/0       3/0    3
B   rule, step 2 both ways          53    448  25.9%        111        6/0       0/4    5
T   rule + tip's target joined      42    469  27.1%        139       10/0      0/14    8

23 s
```
