"""python3 sim/run.py [rule|search|slide|kinds|drawn] [histories per world] [seed]: see README.md."""

from __future__ import annotations

import random
import sys
import time
from collections import Counter
from multiprocessing import Pool

import offer
from model import MIXES, TITLES, History, drawn
from rules import ALL, Case, Past

ORACLE = {"the lines alone": lambda c: True, "the rule": Case.rule, "oracle at the source": Case.oracle}
BOTH_ENDS = {"oracle at both ends": Case.oracle_both}
RULE = {
    **ORACLE, **BOTH_ENDS,
    "the rule, first parents": lambda c: c.rule(first=True),
    **{f"without step {n}": lambda c, n=n: c.rule(ALL - {n}) for n in (1, 2, 3, 4, 5)},
    "without step 6 (joins)": lambda c: c.rule(ALL | {"join"}),
    "without `same bytes` return": lambda c: c.rule(by_bytes=False),
    "without `a line names it`": lambda c: c.one_stood(),
}
S, M, B, W = {"slid"}, {"left"}, {"brought"}, {"acts"}
LINEAGE = {
    "L   lineage": lambda c: c.lineage(),
    "LS  L and S": lambda c: c.lineage(steps=ALL | W | B | S),
    "LS' L and S'": lambda c: c.lineage(steps=ALL | W | B | M),
    "LSS' L, S and S'": lambda c: c.lineage(steps=ALL | W | B | S | M),
    "KSS' the same, the tip's lines": lambda c: c.lineage(steps=ALL | B | S | M, tip_file=True),
}
SLID = {
    **ORACLE, **BOTH_ENDS,
    "S   rule + slid in": lambda c: c.rule(ALL | S),
    "S'  rule + slid out": lambda c: c.rule(ALL | M),
    "SS' both": lambda c: c.rule(ALL | S | M),
    "ESS' both, equal text returns": lambda c: c.rule(ALL | S | M, equal=True),
    **LINEAGE,
}
SEARCH = {
    **ORACLE, **BOTH_ENDS,
    "E   rule + equal text returns": lambda c: c.rule(equal=True),
    "W   rule, step 2 where it acts": lambda c: c.rule(ALL | W),
    "B   rule, step 2 both ways": lambda c: c.rule(ALL | B),
    "P   rule + the line's parent": lambda c: c.rule() and c.parent_held(),
    "A   rule + one at the target": lambda c: c.rule() and c.alone_at_target(),
    "T   rule + tip's target joined": lambda c: c.rule() and c.lineage(equal=False, source_by_rule=True),
    "ET  E and T": lambda c: c.rule(equal=True) and c.lineage(source_by_rule=True),
    "L   lineage": lambda c: c.lineage(),
    "L, the tip's lines alone": lambda c: c.lineage(tip_file=True),
    "L, step 2 one way": lambda c: c.lineage(steps=ALL | W),
    "L, step 2 anywhere": lambda c: c.lineage(steps=ALL | B),
    "L, any body in new lines": lambda c: c.lineage(any_body=True),
    "L, no equal text": lambda c: c.lineage(equal=False),
    "L, equal text everywhere": lambda c: c.lineage(equal_everywhere=True),
    "L, exact copies followed": lambda c: c.lineage(copies=True),
}
DRAWN = {**SLID, **{n: SEARCH[n] for n in SEARCH if n[:3] in ("E  ", "W  ", "B  ", "T  ")}}
KINDS = {"the rule": ALL, "S": ALL | S, "S'": ALL | M, "SS'": ALL | S | M, "LSS'": ALL | W | B | S | M}
TABLES = dict(rule=RULE, search=SEARCH, slide=SLID, 
              kinds={n: lambda c, n=n, k=k: c.lineage(steps=k) if n[0] == "L" else c.rule(k) for n, k in KINDS.items()},
              drawn=DRAWN)
CITATIONS = 14


def world(job) -> tuple[str, str, Counter]:
    table, mix, titles, histories, seed = job
    rng, count = random.Random(f"{seed} {mix} {titles}"), Counter()
    acts, common = (drawn(rng), dict(common=rng.choice((.05, .2, .5, 1)))) if table == "drawn" else (
        MIXES[mix], TITLES[titles])
    for _ in range(histories):
        h = History(rng, acts, common)
        cited = set()
        for _ in range(CITATIONS):
            c = rng.choice(h.tips)
            if h.commits[c].state:
                cited.add((c, rng.choice(sorted(h.commits[c].state))))
        count["citations"] += len(cited)
        now = h.commits[h.tip].state
        past, found, said, wrong_here = Past(h.commits, h.tip), offer.trail(h.commits[h.tip]), {}, set()
        for c, a in sorted(cited):
            if a in now:
                continue
            if a not in said:
                target = offer.offered(found, a)
                said[a] = target, target and [n for n, rule in TABLES[table].items() if rule(Case(past, a, target))]
            target, passed = said[a]
            if target is None:
                continue
            right = h.commits[c].state[a].uid == now[target].uid
            count["right" if right else "wrong"] += 1
            one = right and Case(past, a, target).oracle_both()
            count["one"] += one
            for name in passed:
                count[name, right] += 1
                count[name, "one"] += one
                if not right:
                    if table == "kinds":
                        count["kind", name, Case(past, a, target).kind(h.commits[c].state[a].uid, KINDS[name])] += 1
                    wrong_here.add(name)
        for name in wrong_here:
            count[name, "histories"] += 1
    return mix, titles, count


def tables(table: str, results: list) -> None:
    for titles in TITLES:
        cols = [(m, c) for m, t, c in results if t == titles]
        print(f"\ntitles: {titles}\n{'':32}" + "".join(f"{m:>21}" for m, _ in cols))
        print(f"{'citations':32}" + "".join(f"{c['citations']:>21,}" for _, c in cols))
        print(f"{'offered: wrong / right':32}" + "".join(f"{c['wrong']:>13,} /{c['right']:>6,}" for _, c in cols))
        for name in TABLES[table]:
            cells = []
            for _, c in cols:
                lost = c["right"] - c[name, True]
                cells.append(f"{c[name, False]} ({c[name, 'histories']}) /{lost:>5} {100 * lost / max(1, c['right']):4.1f}%")
            print(f"{name:32}" + "".join(f"{x:>21}" for x in cells))


def against_the_rule(table: str, results: list) -> None:
    """The totals over every world, and in how many worlds each rule does better (-) or worse (+) than the rule.
    `avoidable`: the right rewrites lost although one true section ever stood at the address."""
    total = sum((c for _, _, c in results), Counter())
    print(f"\n{len(results)} worlds, {total['citations']:,} citations, offered {total['wrong']:,} wrong, "
          f"{total['right']:,} right\n{'':32}{'wrong':>6}{'lost':>7}{'':7}{'avoidable':>11}{'wrong -/+':>11}"
          f"{'lost -/+':>10}   worlds better on one and worse on none")
    for name in TABLES[table]:
        lost, wrong = total["right"] - total[name, True], total[name, False]
        by = [(c[name, False] - c["the rule", False], c["the rule", True] - c[name, True]) for _, _, c in results]
        less, more, fewer, further = (sum(t) for t in zip(*((w < 0, w > 0, l < 0, l > 0) for w, l in by)))
        clean = sum(w <= 0 and l <= 0 and (w, l) != (0, 0) for w, l in by)
        print(f"{name:32}{wrong:>6}{lost:>7}{100 * lost / total['right']:>6.1f}%{total['one'] - total[name, 'one']:>11}"
              f"{f'{less}/{more}':>11}{f'{fewer}/{further}':>10}{clean:>5}")


def by_kind(results: list) -> None:
    """The wrong rewrites let through, over every world, by what fooled the rule."""
    total = sum((c for _, _, c in results), Counter())
    found = sorted({k[2] for k in total if k[0] == "kind"})
    print(f"{'':48}" + "".join(f"{n:>10}" for n in KINDS))
    for kind in found:
        print(f"{kind:48}" + "".join(f"{total['kind', n, kind]:>10}" for n in KINDS))


def main() -> None:
    table = sys.argv[1] if len(sys.argv) > 1 else "rule"
    histories, seed = (int(sys.argv[n]) if len(sys.argv) > n else d for n, d in (
        (2, dict(rule=2500, search=1200, slide=1500, kinds=4000, drawn=150)[table]), (3, 1)))
    began = time.time()
    worlds = [(table, k, "", histories, seed) for k in range(60)] if table == "drawn" else [
        (table, m, t, histories, seed) for t in TITLES for m in MIXES]
    with Pool(2) as pool:
        results = pool.map(world, worlds, chunksize=1)
    print(f"{table}, {histories} histories a world, seed {seed}")
    if table == "kinds":
        by_kind(results)
    else:
        if table != "drawn":
            tables(table, results)
        against_the_rule(table, results)
    print(f"\n{time.time() - began:.0f} s")


if __name__ == "__main__":
    main()
