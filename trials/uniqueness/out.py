"""The way out: legitimate work that is refused does what the printed `next:` says, mechanically, a bounded number of
times, as a person who knows the truth would: each `if …:` is answered from the trial's facts, a question at a terminal
from every grant ever made. A loop, a line that cannot be carried out or a bound reached is a stuck refusal."""
import re
import truth
from lib import KEYS, NUMBERED, R, slug

LIMIT = 6
STARTS = re.compile(r"(?:^|(?<=[ :]))(?:tessr|git|mkdir) ")

def clauses(line):
    """[(condition or None, action)] of one `next:` text."""
    got = []
    for part in re.split(r"; (?=(?:or )?(?:if|to|else) )", line):
        m = re.match(r"((?:if|to) .*?), ((?:change|delete) .*)", part) or re.match(r"(?:or )?((?:if|to) .*?): (?=\S)(.*)", part)
        got.append((m[1], ("at a terminal: " if "at a terminal" in m[1] else "") + m[2]) if m else (None, part))
    return got

def holds(w, c, cond, argv):
    """Is a printed condition true? None: the trial does not know."""
    if cond is None: return True
    ids = re.findall(r"\b((?:DEC|NOT|WIP|TERM)-\d+)\b", cond); given = {r["id"] for r in w.reports}
    if "fork" in cond or "copy" in cond: return bool(w.facts.get("fork"))
    if "ever gave numbers" in cond or "was deleted" in cond:
        t = truth.read(w); return any(t.greatest(k) for k in w.keys if re.search(rf"\b{k}\b", cond)) or "was deleted" in cond and not w.facts.get("fork")
    if "none did" in cond: return True                               # reached only where the clause before it is false
    if "or if you do not know" in cond or "tessr gave" in cond: return any(i in given for i in ids) or bool(w.facts.get("mistake"))
    if "by hand" in cond: return not any(i in given and not w.facts.get("landed between") for i in ids)
    if "is this file" in cond: return bool(w.facts.get("landed between"))
    if re.search(r"if (it is |[A-Z]+-\d+ is )", cond) and ids: return bool(w.facts.get("same document"))
    if "new document" in cond: return True
    if "number of its own" in cond: return not w.facts.get("same document")
    if "very row" in cond or "very file" in cond: return bool(w.facts.get("same document"))
    if "should reach the remote" in cond: return True
    return None

def choose(w, c, line, argv):
    all_ = clauses(line); known = [(holds(w, c, cond, argv), a) for cond, a in all_]
    return next((a for h, a in known if h), None) or next((a for h, a in known if h is None), None)

def put_back(w, c, key_list):
    """The owner puts a deleted ledger back from the clone that saw the most; with that clone gone, starts above it."""
    t = truth.read(w); keys = [k for k in key_list if not t.head_at(10**9, k, c if w.local else "r.git") and t.greatest(k)]
    if not keys: return w.word(c, "setup", "converge")
    best = max(w.names, key=lambda n: sum(t.best(n, k) for k in keys))
    if all(t.best(best, k) >= t.greatest(k) for k in keys):
        w.run(best, "setup", "converge", "--plan"); return w.word(best, "setup", "converge")
    r = None
    for k in keys: r = w.button(c, k, "ledger", "reset", k, "--floor", str(t.greatest(k)))
    return r

def explain(w, c, code, argv):
    r = w.run(c, "explain", code); text = re.sub(r"\s+", " ", r.out)   # it wraps its lines anywhere
    if code == "E-ALLOC-ABSENT":
        if w.facts.get("fork"):
            m = re.search(r"git remote rename origin fork && git\s+remote add origin <[^>]+>(?:\s*&&\s*(?:git|tessr)(?:\s+(?!&&)[\w./-]+)+)*", text)
            return do(w, c, re.sub(r"\s+", " ", m[0]) if m else "tessr explain names no route to the upstream", argv)
        return put_back(w, c, w.keys)
    if code == "E-ALLOC-LANDED":
        if w.facts.get("mistake"):
            if "storage.exclude" not in text: return None
            p = w.root / c / ".tessera/registries.toml"; w.pull(c); name = w.facts["mistake"].rsplit("/", 1)[1]; key = w.facts["mistake"].split("/")[1]
            p.write_text(p.read_text().replace(f'path = "docs/{key}"\n', f'path = "docs/{key}"\nexclude = ["{name}"]\n')); w.excluded.add(w.facts["mistake"])
            return R(("land the exclusion",), 0 if w.land(c, "exclude") else 1, "", "")
        if "tessr system fetch" not in text: return None
        t = truth.read(w); best = max(w.names, key=lambda n: sum(t.best(n, k) for k in w.keys)); r = w.run(best, "system", "fetch")
        return step(w, best, r, ("system", "fetch")) if r.rc else r
    return None

def do(w, c, action, argv, depth=0):
    """One printed action. The result of its last command, or None where it cannot be carried out."""
    if "another title" in action: return "retitle"
    m = re.search(r"take \S+ out of .*?(?:name|line).*?then (?:adopt it: )?(tessr adopt) <its path>( --plan)?", action)
    if m:
        for f in sorted((w.root / c / "docs").rglob("*.md")):
            n = NUMBERED.match(f.name); rel = str(f.relative_to(w.root / c))
            if n and rel in w.facts.get("by hand", ()):
                new = f.with_name(re.sub(r"^(DEC|NOT)-\d+-?", "", f.stem) + "x.md"); text = re.sub(r"^# (DEC|NOT)-\d+ — ", "# ", f.read_text()); f.unlink(); new.write_text(text); w.git(c, "add", "-A")
                return plan(w, c, w.run(c, "adopt", str(new.relative_to(w.root / c)), "--plan"), argv)
        return None
    m = re.search(r"change its title, edit line (\d+) of \.tessera/moves", action)
    if m:
        p = w.root / c / ".tessera/moves"; ls = p.read_text().splitlines(); f = ls[int(m[1]) - 1].split("\t"); path, key = f[2].split("#"); d = w.root / c / path; new = w.title()
        rows = d.read_text().splitlines(); rows = [re.sub(r"^\| [^|]*\|", f"| {new} |", l) if l.startswith("|") and slug(l.split("|")[1]) == key else l for l in rows]
        d.write_text("\n".join(rows) + "\n"); f[2] = f"{path}#{new}"; ls[int(m[1]) - 1] = "\t".join(f); p.write_text("\n".join(ls) + "\n"); w.commit(c, "retitle")
        return R(("edit",), 0, "", "")
    m = re.search(r"\[registries\.(\w+)\.reused\] (\d+) = \"(\w+)\"", action)
    if m:
        w.pull(c); p = w.root / c / ".tessera/registries.toml"; p.write_text(p.read_text() + f'\n[registries.{m[1]}.reused]\n{m[2]} = "{m[3]}"\n'); w.reused.setdefault(KEYS[m[1]], {})[int(m[2])] = m[3]
        return R(("land it as reused",), 0 if w.land(c, "reused") else 1, "", "")
    if "drop the number it states" in action:                        # a file at or below a floor: its number goes, then it is adopted
        w.pull(c)
        for f in sorted((w.root / c / "docs").rglob("*.md")):
            if NUMBERED.match(f.name): f.with_name(f"{slug(f.read_text().splitlines()[0])}-was.md").write_text(re.sub(r"^# (DEC|NOT)-\d+ — ", "# ", f.read_text())); f.unlink()
        return R(("drop the numbers",), 0 if w.land(c, "drop") else 1, "", "")
    m = STARTS.search(action)
    if not m: return None
    line = action[m.start():].split("; then ")[0]; line = re.split(r"; until this commit| \(|, then land|; land ", line)[0]
    line = re.sub(r"<the URL of[^>]*>", str(w.facts.get("upstream", "")), line) if w.facts.get("upstream") else line
    if "<" in line: return None
    m = re.fullmatch(r"tessr explain (E-[A-Z-]+)", line)
    if m: return explain(w, c, m[1], argv)
    if line == "tessr setup converge":
        if "terminal" not in action: return w.sh(c, line)
        r = w.word(c, "setup", "converge"); return put_back(w, c, w.keys) if r.rc and any("no longer holds" in q for q in r.asked) else r
    if line == "tessr draft stop --plan": return w.validate(c)
    return plan(w, c, w.sh(c, line), argv, depth)

def plan(w, c, r, argv, depth=0):
    """A plan is applied by the line it prints; a refusal met on the way is followed in its turn."""
    if r.rc: return step(w, c, r, argv, depth + 1) if depth < 3 else None
    said = " ".join(r.argv); d = re.search(r"^digest (\w+)", r.out, re.M)
    if d and "ledger reset" in said and "nothing to reset" not in r.out:                 # a red button: its owner applies it
        a = [x for x in said.split("tessr ")[-1].split() if x not in ("(printed)", "--plan")]; x = w.run(c, *a, "--confirm", a[2], "--digest", d[1])
        if x.code == "E-DRAFT-SHARED":                                                   # the person told of it runs it on a branch that does not draft
            w.commit(c); w.git(c, "switch", "-q", "main"); x = w.button(c, a[2], *a); w.git(c, "switch", "-q", "-")
        return x
    if "--plan" in said and r.nexts:
        line = r.nexts[-1]
        return do(w, c, line.split("draft: ")[-1], argv, depth + 1) if depth < 3 else None
    return r

def step(w, c, r, argv, depth=0):
    """Follow the refusal `r` once. None: its line leads nowhere."""
    for line in r.nexts:
        if line.startswith(("tessr setup hooks",)): continue
        action = choose(w, c, line, argv)
        if action: return do(w, c, action, argv, depth)
    return None

def must(w, c, *argv, limit=LIMIT, run=None):
    """Legitimate work: it ends 0, at once or by the lines it prints, else it is reported as stuck."""
    w.facts["asked out"] = w.facts.get("asked out", 0) + 1; run = run or (lambda a: w.run(c, *a)); r = run(argv); trail, before = [], None
    while r.rc and len(trail) < limit:
        now = (r.code, tuple(re.sub(r"tok\d+|[0-9a-f]{12,40}", "", n) for n in r.nexts)); trail.append(r.code or r.err.strip()[-80:])
        if trail[-3:] == [r.code] * 3 and now == before: break       # the same refusal, three times over
        before = now; x = step(w, c, r, argv)
        if x is None: trail.append("no action: " + (r.nexts[0] if r.nexts else "no next: printed")[:240]); break
        if x == "retitle":
            if argv[0] != "mint": trail.append("another title, for " + argv[0]); break
            argv = (*argv[:2], w.title(), *argv[3:])
        r = run(argv)
    if r.rc: w.stuck.append(f"tessr {' '.join(argv)[:80]} in {c}: {' > '.join(trail)}")
    return r
def must_validate(w, c, limit=LIMIT):
    return must(w, c, "draft", "stop", limit=limit, run=lambda a: w.validate(c, commit=True))
