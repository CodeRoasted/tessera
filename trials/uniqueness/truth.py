"""What is true after a run, read without the product: the journal the remote wrote, every ledger commit any ref ever
named, every document any branch ever held, and what each command printed with exit 0. `judge` returns the broken
promises, each with the rule of the contract that closes that way (RULES), and how often each rule was put to the test."""
from __future__ import annotations
import re, subprocess, unicodedata
from lib import GIT, KEYS, KEY_OF, NUMBERED, TOK, slug

RULES = {
 "R0": "a grant is a compare-and-swap proved by its read-back: recorded once, kept, never below the counter",
 "R1": "no ledger starts, and none is put back, without a person's word",
 "R2": "no number is given at or below one that landed above the counter; every grant compares again on its read-back",
 "R3": "a grant counts from the greatest counter on record: the ledger's, a floor, a clear's witness; `reused` is passed over",
 "R4": "a place, a path or a row's key, holds one entry",
 "R5": "a `map` line is a draft's by its title or its place: two documents get two numbers, one draft gets one",
 "R6": "nothing rests on a ledger that lacks a grant this clone saw",
 "K": "nothing in use is deleted",
 "W": "legitimate work that is refused is led out by the printed `next:`",
}
def fold(p): return unicodedata.normalize("NFC", unicodedata.normalize("NFC", p).casefold())
def num(gid): return int(gid.split("-")[1])

class Truth: pass

def batch(repo, names):
    p = subprocess.run([GIT, "cat-file", "--batch"], cwd=repo, input="".join(n + "\n" for n in names).encode(), capture_output=True).stdout; got, at = [], 0
    while at < len(p):
        nl = p.index(b"\n", at); head = p[at:nl].split(b" ")
        if head[-1] in (b"missing", b"ambiguous"): got.append(None); at = nl + 1; continue
        n = int(head[-1]); got.append(p[nl + 1:nl + 1 + n].decode("utf-8", "replace")); at = nl + 2 + n
    return got

def graph(repo, heads):
    """{commit: parents}, parents first."""
    if not heads: return {}
    p = subprocess.run([GIT, "rev-list", "--parents", "--reverse", "--topo-order", "--stdin"], cwd=repo, input="\n".join(heads) + "\n", capture_output=True, text=True).stdout
    return {l.split()[0]: l.split()[1:] for l in p.splitlines()}

def read(w):
    t = Truth(); t.w = w; t.events = [l.split(" ") for l in (w.root / "journal").read_text().splitlines()]
    t.updates = {}                                                   # (repo, key): [(event index, sha or None)]
    t.main, t.record, t.act, t.begin, t.end, t.words, t.running = [], [], [], {}, {}, {}, {}
    alive, t.ready = set(), -1
    for x, e in enumerate(t.events):
        if e[0] == "ref":
            _, repo, sha, ref = e; sha = None if set(sha) == {"0"} else sha
            if ref.startswith("refs/tessera/alloc/"): t.updates.setdefault((repo, ref[19:]), []).append((x, sha))
            elif ref.startswith("refs/tessera/floor/") or ref == "refs/tessera/cleared": t.record.append((x, repo, ref, sha))
            elif ref == "refs/heads/main" and sha: t.main.append((x, repo, sha))
            t.running[x] = set(alive)
        elif e[0] == "begin": t.begin[int(e[1])] = x; alive.add(int(e[1]))
        elif e[0] == "end": t.end[int(e[1])] = x; alive.discard(int(e[1]))
        elif e[0] == "word": t.words.setdefault(int(e[1]), set()).update(e[2:])
        elif e[0] == "act": t.act.append((x, *e[1:]))
        elif e[0] == "ready": t.ready = x
    t.repos = ["r.git"] + sorted({r for r, _ in t.updates} - {"r.git"})
    # every ledger commit any ref of any repository of the trial ever named
    t.commits = {}                                                   # sha: dict(key, parents, counter, rows, op, map, at)
    for (repo, key), ups in t.updates.items():
        g = graph(w.root / repo, sorted({s for _, s in ups if s})); shas = [s for s in g if (s, key) not in t.commits]
        data = batch(w.root / repo, [f"{s}:{f}" for s in shas for f in ("counter", "op", "entries", "map")])
        for i, s in enumerate(shas):
            c, op, rows, mp = data[4*i:4*i+4]
            t.commits[(s, key)] = dict(sha=s, key=key, parents=g[s], counter=int(c) if c and c.strip().isdigit() else 0, op=(op or "").splitlines(), map=(mp or "").splitlines(),
                rows={int(l.split("\t")[0]): (l.split("\t")[1], l.split("\t")[2]) for l in (rows or "").splitlines() if l.count("\t") > 1}, at={})
        for x, s in ups:                                             # when each commit first stood on that repository
            todo = [s] if s else []
            while todo:
                c = t.commits.get((todo.pop(), key))
                if c and repo not in c["at"]: c["at"][repo] = x; todo += c["parents"]
    # every document any branch ever held, and when it landed
    t.docs, t.landed = {}, []                                        # {number: {token: places}}, [(event, number, token, path)]
    t.tips = [subprocess.run([GIT, "for-each-ref", "--format=%(objectname)", "refs/heads", "refs/remotes"], cwd=w.root / n, capture_output=True, text=True).stdout.split() for n in w.names]
    seen_blob = {}
    for n, tips in [("r.git", [s for _, r, s in t.main if r == "r.git"]), *zip(w.names, t.tips)]:
        if not tips: continue
        raw = subprocess.run([GIT, "log", "-m", "--raw", "--no-abbrev", "--no-renames", "--root", "--diff-filter=AM", "--format=%H", "--stdin", "--", "docs"], cwd=w.root / n, input="\n".join(sorted(set(tips))) + "\n", capture_output=True, text=True).stdout
        found, commit = [], None
        for l in raw.splitlines():
            if l.startswith(":"): found.append((commit, l.split("\t")[0].split(" ")[3], l.split("\t")[1]))
            elif l: commit = l.split()[0]
        need = sorted({b for _, b, p in found if NUMBERED.match(p.rsplit("/", 1)[-1]) and b not in seen_blob})
        seen_blob.update(zip(need, batch(w.root / n, need)))
        when = {}
        if n == "r.git":
            g = graph(w.root / n, sorted(set(tips)))
            for x, r, s in t.main:
                todo = [s] if r == "r.git" else []
                while todo:
                    c = todo.pop()
                    if c not in when: when[c] = x; todo += g.get(c, [])
        for commit, b, p in found:
            m = NUMBERED.match(p.rsplit("/", 1)[-1]); tok = TOK.search((seen_blob.get(b) or "").split("\n", 1)[0]) if m else None
            if not tok: continue
            t.docs.setdefault(f"{m[1]}-{int(m[2])}", {}).setdefault(tok[0], set()).add(n)
            if n == "r.git" and commit in when: t.landed.append((when[commit], f"{m[1]}-{int(m[2])}", tok[0], p))
    t.landed.sort()
    for n in w.names:
        for f in (w.root / n / "docs").rglob("*.md"):
            m = NUMBERED.match(f.name); tok = TOK.search(f.read_text().split("\n", 1)[0]) if m else None
            if tok: t.docs.setdefault(f"{m[1]}-{int(m[2])}", {}).setdefault(tok[0], set()).add(f"{n}:worktree")

    def ancestors(sha, key):
        out, todo = set(), [sha]
        while todo:
            s = todo.pop()
            if s not in out and (s, key) in t.commits: out.add(s); todo += t.commits[(s, key)]["parents"]
        return out
    t.ancestors = ancestors
    def given(sha, key): return set().union(*(t.commits[(s, key)]["rows"] for s in ancestors(sha, key)), set()) if sha else set()
    t.given = given
    t.greatest = lambda key: max([num(r["id"]) for r in w.reports if KEY_OF[r["id"].split("-")[0]] == key] + [c["counter"] for c in t.commits.values() if c["key"] == key], default=0)
    t.best = lambda clone, key: max([t.commits[(s, k)]["counter"] for c, k, s, _ in w.seen if c == clone and k == key and (s, k) in t.commits], default=0)
    def head_at(x, key, repo="r.git"):
        h = None
        for y, s in t.updates.get((repo, key), []):
            if y > x: break
            h = s
        return h
    t.head_at = head_at
    def record_at(x, prefix, repo="r.git"):
        """The greatest counter a floor or a clear's witness holds for the prefix, when event x happens."""
        now = {}
        for y, r, ref, s in t.record:
            if y > x: break
            if r == repo: now[ref] = s
        got = [0]
        f = now.get(f"refs/tessera/floor/{prefix}"); c = now.get("refs/tessera/cleared")
        for text in batch(w.root / repo, [f"{f}:counter"] if f else []): got.append(int((text or "0").strip() or 0))
        for text in batch(w.root / repo, [f"{c}:counters"] if c else []): got += [int(l.split("\t")[1]) for l in (text or "").splitlines() if l.startswith(prefix + "\t")]
        return max(got)
    t.record_at = record_at
    return t

def landed_above(t, x, prefix, counter, repo="r.git"):
    """The greatest number of the prefix that stood, or had stood, on the default branch before event x, above the counter."""
    if "horizon" in t.w.flags or t.w.local: return None
    got = [(num(g), g, d) for y, g, d, p in t.landed if y < x and g.startswith(prefix + "-") and num(g) > counter and p not in t.w.excluded and num(g) not in t.w.reused.get(prefix, ())]
    return max(got) if got else None

def judge(w):
    """([(rule, text)], {rule: times put to the test}). A thing the contract states as a limit goes to `w.limits`."""
    t = read(w); bad, tested = [], dict.fromkeys(RULES, 0)
    def say(rule, text):
        if (rule, text) not in bad: bad.append((rule, text))
    moved = {}                                                       # key: first event at which somebody moved its ledger back
    for a in t.act:
        if a[1] in ("rewind", "delete", "copy"): moved.setdefault(a[2], a[0])
    who = lambda x: sorted(t.running.get(x, ()))
    # 1. how each ledger ref moved
    for (repo, key), ups in t.updates.items():
        prefix, prev = KEYS.get(key, key.upper()), None
        for x, s in ups:
            run = [i for i in who(x) if w.commands[i]["clone"]]; argvs = [w.commands[i]["argv"] for i in run]
            text = " | ".join(" ".join(a) for a in argvs)[:160]
            if s and (s, key) not in t.commits: prev = s; continue
            if x > t.ready and run and s and prev is None:
                tested["R1"] += 1
                worded = any(key in t.words.get(i, ()) or ("--new-ledger" in w.commands[i]["argv"] and key in w.commands[i]["argv"]) for i in run)
                published = not any(z and t.commits.get((z, key), {}).get("rows") for y, z in ups if y < x) and any(r in {w.commands[i]["clone"] for i in run} and k == key and any(y < x and z == s for y, z in u) for (r, k), u in t.updates.items())
                covered = t.record_at(x, prefix, repo) >= t.commits[(s, key)]["counter"] and t.record_at(x, prefix, repo) > 0 and "reset" not in text
                raised = "reset" in text and ("--floor" in text or t.record_at(x, prefix, repo) > 0)   # an owner starts above every number
                fetched = repo != "r.git" and not repo.endswith(".git") and s == t.head_at(x, key)        # Local mode takes the remote's own head
                if not (worded or published or covered or raised or fetched):
                    known = any(z == s for y, z in ups if y < x and z)
                    say("R1", f"{key}: a ledger was {'put back at counter %d' % t.commits[(s, key)]['counter'] if known else 'started'} with no person's word, by: {text}")
            if run and prev and s and prev not in t.ancestors(s, key): say("R0", f"{key}: moved from {prev[:8]} to {s[:8]}, which does not descend from it, by: {text}")
            if run and prev and not s and (repo.endswith(".git") or w.local and not t.head_at(x, key)) and not re.search("purge|clear", text): say("K", f"{key}: its ledger was deleted by: {text}")
            prev = s
    def withdrawn(key, n, x):
        """The act that gave it at event x told it to nobody, and the ledger released it since: no document holds it."""
        head = t.head_at(10**9, key); state = t.commits.get((head, key), {}).get("rows", {}).get(n, ("",))[0]
        return state == "released" and not any(num(r["id"]) == n and KEY_OF[r["id"].split("-")[0]] == key and t.end.get(r["i"], 0) >= x for r in w.reports)
    # 2. each commit against its parents
    for (sha, key), c in t.commits.items():
        prefix = KEYS.get(key, key.upper()); before = max([t.commits[(p, key)]["counter"] for p in c["parents"] if (p, key) in t.commits], default=0)
        held = set().union(*(t.commits[(p, key)]["rows"] for p in c["parents"] if (p, key) in t.commits), set()); new = sorted(set(c["rows"]) - held)
        if c["counter"] < before: say("R0", f"{key}: the counter fell from {before} to {c['counter']} at {sha[:8]}")
        minted = {int(m[1]): m[2] for l in c["op"] if (m := re.match(r"mint (\d+) (.*)", l))}
        for n in minted:
            if n <= before: say("R0", f"{prefix}-{n} minted at {sha[:8]} though the counter was {before}")
        places = {}
        for n, (state, place) in c["rows"].items():
            if state in ("active", "retired", "removed") and key != "lexicon": places.setdefault(fold(place), set()).add(n)
        for place, ns in places.items():
            if len(ns) > 1 and not any(len({n for n, (s, q) in t.commits[(p, key)]["rows"].items() if fold(q) == place}) > 1 for p in c["parents"] if (p, key) in t.commits):
                say("R4", f"{key}: {', '.join(f'{prefix}-{n}' for n in sorted(ns))} hold one place, {place}")
        if not c["parents"] or any(l.startswith("reset ") for l in c["op"]): continue
        repo, x = min(((r, y) for r, y in c["at"].items()), key=lambda z: z[1], default=(None, None))
        if x is None or x <= t.ready or not new or key == "lexicon" and not minted and not any(l.startswith("bind") for l in c["op"]): continue
        stated = {n for n in new if n not in minted and (m := NUMBERED.match(c["rows"][n][1].rsplit("/", 1)[-1])) and int(m[2]) == n and "DEC" == prefix or f"NOT-{n}.md" == c["rows"][n][1]}
        rec = t.record_at(x, prefix, repo)
        if rec > before: tested["R3"] += 1
        for n in set(new) - stated:
            if n <= rec and "horizon" not in w.flags and not withdrawn(key, n, x): say("R3", f"{prefix}-{n} given though a floor or a clear's witness records {rec}")
            if n in w.reused.get(prefix, ()): say("R3", f"{prefix}-{n} given though the configuration declares it reused")
        start = min([t.begin[i] for i in who(x)], default=x); top = landed_above(t, start, prefix, max(before, rec)) if repo == "r.git" else None
        if top:
            tested["R2"] += 1; first = top[0] in new and any(d == top[2] for d in [r["doc"] for r in w.reports if r["id"] == top[1]])
            low = [n for n in new if n < top[0] or n == top[0] and not first]
            told = [r for r in w.reports if KEY_OF[r["id"].split("-")[0]] == key and num(r["id"]) in low and r["i"] in who(x)]
            if told: say("R2", f"{', '.join(r['id'] for r in told)} given though {top[1]} ({top[2]}) had landed above the counter {before}")
    # 3. what was reported
    first = {}
    for r in w.reports:
        gid, key, n = r["id"], KEY_OF[r["id"].split("-")[0]], num(r["id"]); prefix = gid.split("-")[0]; i = r["i"]
        rows = [c for c in t.commits.values() if c["key"] == key and n in c["rows"]]
        if key in w.keys and not rows: say("R0", f"{gid} ({r['doc']}) was reported and no ledger ever recorded it"); continue
        tested["R0"] += 1
        # the commit that gave it, by the title it records or by the time it landed; the fence is when it was pushed
        mine = [c for c in rows if any(l == f"mint {n} {r['doc']}" for l in c["op"])] or rows
        at = min([y for c in mine for y in c["at"].values() if y >= t.begin[i]], default=t.end.get(i, 10**9))
        others = [(o["i"], o) for o in w.reports if o["id"] == gid and slug(o["doc"]) != slug(r["doc"]) and o["i"] < i]
        landed = [(y, d) for y, g, d, p in t.landed if g == gid and slug(d) != slug(r["doc"]) and y < at and p not in w.excluded]
        if others or landed:
            other = others[0][1] if others else None; saw = [s for c, k, s, j in w.seen if c == r["clone"] and k == key and j < i and (s, k) in t.commits and n in t.given(s, k)]
            text = f"{gid} was given to {r['doc']} by {r['clone']} though it was {('given to ' + other['doc'] + ' by ' + other['clone']) if other else landed[0][1] + ', landed'}"
            started = any(rule == "R1" and x.startswith(key + ":") for rule, x in bad)
            if other and other["pid"] and other["pid"] == r["pid"] and not w.limits: say("R5", text + f", both drafted as {r['pid']}")
            elif n <= t.record_at(at, prefix) and "horizon" not in w.flags: say("R3", text + "; a floor or a witness records it")
            elif landed: say("R2", text + ("" if not others else f"; {landed[0][1]} had landed"))
            elif other and saw: say("R6", text + "; this clone had seen that grant")
            elif started: say("R1", text)
            elif w.limits: w.hits.append(text)
            elif key in moved: w.limits.append("rewound or replaced, the lost number never landed, the clone never saw it"); w.hits.append(text)
            else: say("R0", text)
        if r["pid"]:
            tested["R5"] += sum(1 for o in w.reports if o["pid"] == r["pid"] and o["i"] != i) > 0
            for o in w.reports:
                if o["pid"] == r["pid"] and o["i"] < i and slug(o["doc"]) == slug(r["doc"]) and o["id"] != gid and "retitled" not in w.flags: say("R5", f"one draft, {r['pid']} ({r['doc']}), was given {o['id']}, then {gid}")
        if key not in moved and not {"purged", "cleared"} & w.flags and not w.facts.get("fork"):
            head = t.head_at(10**9, key, r["clone"] if w.local or "to local" in w.flags and t.head_at(10**9, key, r["clone"]) else "r.git")
            if head and n not in t.given(head, key) and not w.limits: say("R0", f"{gid} ({r['doc']}) is gone from the ledger")
    # 3b. a number told to somebody, by a grant that the ledger still holds, then released though nobody reset the ledger
    for r in w.reports:
        key, n = KEY_OF[r["id"].split("-")[0]], num(r["id"]); repo = r["clone"] if w.local else "r.git"; head = t.head_at(10**9, key, repo); c = t.commits.get((head, key))
        if not c or c["rows"].get(n, ("",))[0] != "released": continue
        chain = [t.commits[(s, key)] for s in t.ancestors(head, key)]
        gave = [d for d in chain if n in d["rows"] and d["rows"][n][0] != "released" and t.begin[r["i"]] <= d["at"].get(repo, -1) <= t.end.get(r["i"], 10**9) and not any(n in t.commits[(q, key)]["rows"] for q in d["parents"] if (q, key) in t.commits)]
        if gave and not any(l.startswith("reset ") for d in chain for l in d["op"]): say("K", f"{r['id']}, given to {r['doc']} by {r['clone']}, was released and nobody reset the ledger")
    # 4. acts of a clone whose own newest head the remote had lost
    for i, cmd in enumerate(w.commands):
        if i not in t.begin or t.begin[i] < t.ready: continue
        for key in w.keys:
            h = t.head_at(t.begin[i], key); mark = [s for c, k, s, j in w.seen if c == cmd["clone"] and k == key and j < i]
            if mark and (mark[-1], key) in t.commits and (h is None or mark[-1] not in t.ancestors(h, key)): tested["R6"] += 1; break
        if not w.local and cmd["argv"][0] in ("mint", "adopt", "sync", "setup") and any(not t.head_at(t.begin[i], k) for k in w.keys): tested["R1"] += 1
        for k in w.keys:
            h = t.head_at(t.begin[i], k)
            if h and (h, k) in t.commits and cmd["argv"][0] in ("mint", "adopt", "sync", "draft") and (cmd["argv"][1:2] == (k,) or cmd["argv"][0] != "mint"):
                counter, places = t.commits[(h, k)]["counter"], {fold(p) for _, p in t.commits[(h, k)]["rows"].values()}
                if landed_above(t, t.begin[i], KEYS[k], counter): tested["R2"] += cmd.get("rc", 1) != 0
                if cmd["argv"][0] == "mint" and k == "wip" and "#" + slug(cmd["argv"][2]) in places: tested["R4"] += 1
    tested["K"] = len(w.commands)
    for i, gone in w.vanished:
        if "(printed)" not in w.commands[i]["argv"][:1] or "git" not in w.commands[i]["argv"][1]: say("K", f"{' '.join(w.commands[i]['argv'])[:90]} lost the text of {gone}")
    tested["W"] = w.facts.get("asked out", 0)
    for s in w.stuck: say(*(s.split(" ", 1) if s.split(" ")[0] in RULES else ("W", s)))
    return bad, tested
