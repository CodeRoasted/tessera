"""Judge's oracle, written from ADR-33.2.6.1 alone. A history: docs[i] = {addr: [(title, body), ...]} or None,
parents[i] = tuple of indices. Lines: ('section', to|'-', title, body|None) leaving A; ('confirm', old, new, body) at A."""
def proved(A, docs, parents, lines, former_ok=True):
    holds = [d.get(A, []) if d else [] for d in docs]
    if any(len(h) > 1 for h in holds):
        return False                                  # one document gives the Address twice
    here = [i for i, h in enumerate(holds) if h]
    leave = [l for l in lines if l[0] == 'section']
    conf = [l for l in lines if l[0] == 'confirm']
    stood = {holds[i][0] for i in here}
    names = {t for t, _ in stood}
    grew = True
    while grew:                                       # "its confirm lines followed by their titles"
        more = {n for _, o, n, _ in conf if o in names} - names
        names |= more; grew = bool(more)
    if not any(t in names for _, _, t, _ in leave):
        return False                                  # no line names a title the section had
    for _, _, t, b in leave:
        if b is None and len({y for x, y in stood if x == t}) > 1:
            return False                              # which one left?
    def same(p, c):
        (ot, ob), (nt, nb) = holds[p][0], holds[c][0]
        if ot == nt and ob == nb: return True                                                   # 1
        for a, secs in docs[p].items():                                                        # 2
            if a != A and (nt, nb) in secs: return False
        for _, _, t, b in leave:                                                               # 3
            if b is not None and (t, b) == (ot, ob): return False
        if ot == nt: return True                                                               # 4
        if ob == nb and ob != '': return True                                                  # 5
        return any((o, n, b) == (ot, nt, ob) for _, o, n, b in conf)                           # 6, 7
    group = {i: {i} for i in here}
    def join(i, j):
        if group[i] is not group[j]:
            g = group[i] | group[j]
            for k in g: group[k] = g
    key = lambda d: tuple(sorted((a, tuple(s)) for a, s in d.items()))
    for i in here:
        for j in here:
            if j < i and key(docs[i]) == key(docs[j]): join(i, j)       # same bytes, one version
        for p in parents[i]:
            if holds[p] and same(p, i): join(p, i)
    return bool(here) and len(group[here[0]]) == len(here)
