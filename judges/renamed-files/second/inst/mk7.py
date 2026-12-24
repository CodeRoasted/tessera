"""Makes gen7.py from gen.py: storages with candidates/exclude and an archive; a cited_from on notes with citing rows and free pages."""
s=open("gen.py").read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
r('import model  # noqa: E402','import model  # noqa: E402\nMODES = ("", \'exclude = ["archive/**"]\\n\', \'candidates = "named"\\nexclude = ["archive/**"]\\n\', \'candidates = "named"\\n\')\nCITES = [False]\nPAGES = ("docs/free/p.md", "docs/free/q.md", "docs/r.md", "guide/s.md", "t.md", "src/u.py")\n\n\ndef cite(draw, tag):\n    return f"As NOTE-1 tells {tag}." if CITES[0] and draw.random() < 0.6 else ""\n\n\ndef page(draw, tag, cites=True):\n    return f"# Page {tag}\\n\\n" + (f"It leans on NOTE-1 as {tag} says.\\n\\n" if cites else "") + words(draw, 40) + "\\n\\n" + words(draw, 20) + tag + "\\n"')
r('    return body(draw, tag, 3, f"## {ident} — Subject {tag}", big, owner)','    text = body(draw, tag, 3, f"## {ident} — Subject {tag}", big, owner)\n    said = cite(draw, tag)\n    return text + (f"\\n{said}\\n" if said else "")')
r('    return f"| {ident} | {tag} {words(draw, 90 if big else 30)} |"','    said = cite(draw, tag)\n    return f"| {ident} | {tag} {said}{words(draw, 90 if big else 30)} |"')
# the start
r('''            config = config.replace(f"#shape.{key}\\n", SHAPES[key] + "\\n" if plan["born"] else f"#shape.{key}\\n\\n")''',
  '''            config = config.replace(f"#shape.{key}\\n", self.shape(key) + "\\n" if plan["born"] else f"#shape.{key}\\n\\n")
        config = config.replace('path = "docs/notes"\\n', 'path = "docs/notes"\\n' + MODES[plan["mode"]])
        CITES[0] = plan["cite"]''')
r('''    def declare(self, on: bool, horizon=False) -> None:''','''    def shape(self, key):
        return SHAPES[key].replace('enforce = "new"\\n', 'enforce = "new"\\ncited_from = ["notes"]\\n') if key == "notes" and self.plan["cite"] else SHAPES[key]

    def declare(self, on: bool, horizon=False) -> None:''')
r('''f"#shape.{key}\\n", SHAPES[key].strip("\\n") + f"\\n#end.{key}\\n") if on''','''f"#shape.{key}\\n", self.shape(key).strip("\\n") + f"\\n#end.{key}\\n") if on''')
r('''        me.commit("the root")''','''        for name, big in (("archive/x", True), ("archive/NOTE-7", True), ("archive/y", False)):
            me.put("notes", name, note(draw, self.tag(), big))
        if plan["cite"]:
            for n, p in enumerate(PAGES[:5]):
                me.write(p, page(draw, self.tag(), n not in (1, 4)))
        me.commit("the root")''')
r('''for name in ("a", "b", "d")[:plan["adopted"]]:''','''for name in ("a", "b", "d")[:0 if plan["mode"] > 1 else plan["adopted"]]:''')
r('''c.git("clean", "-qfd", "docs", ".tessera")''','''c.git("clean", "-qfd")''',2)
# loose
r('''                and (f"{where.path}/{d.place}" if where.kind == "directory" else where.path + d.place) not in drafts]''','''                and (f"{where.path}/{d.place}" if where.kind == "directory" else where.path + d.place) not in drafts
                and (where.kind == "file" or self.candidate(c, d.place))]

    def candidate(self, c, place):
        said = c.config()["registries"]["notes"]["storage"]
        if said.get("exclude") and place.startswith("archive/"):
            return False
        return said.get("candidates") != "named" or re.search(r"(^|/)NOT[EA]-\\d+", place) is not None

    def act_archive(self, c, i, j, k, m) -> None:
        """A note put in the archive folder, or one brought out of it or copied from it, alone or with an edit; or the storage's lines changed."""
        where, docs = c.place("notes").path, c.docs("notes")
        folder = c.path / where / "archive"
        kept = sorted(p.name for p in folder.glob("*.md")) if folder.is_dir() else []
        if k % 7 == 6:
            text = c.read(model.CONFIG)
            for line in MODES[1:]:
                text = text.replace(line, "")
            text = text.replace(f'path = "{where}"\\n', f'path = "{where}"\\n' + MODES[m % 4])
            c.write(model.CONFIG, text)
            return self.done(c, f"{c.name}: the storage's lines are now {MODES[m % 4].split()}")
        if k % 7 < 2 and docs:
            a = sorted(docs)[i % len(docs)]
            if f"{a}.md" in kept:
                return
            folder.mkdir(parents=True, exist_ok=True)
            c.git("mv", f"{where}/{a}.md", f"{where}/archive/{a}.md")
            return self.done(c, f"{c.name}: git mv {a} archive/{a}")
        free = self.free(c)
        if not kept or not free:
            return
        a, b = kept[i % len(kept)], free[j % len(free)]
        text = c.read(f"{where}/archive/{a}")
        if k % 7 != 5:
            c.git("rm", "-q", f"{where}/archive/{a}")
        op = ("", "", "crlf", "blank", "sub", "grow1")[m % 6]
        c.put("notes", b, edited(text, op, m) if op else text)
        self.done(c, f"{c.name}: archive/{a} {'copied' if k % 7 == 5 else 'moved'} to {b} {op}")

    def act_page(self, c, i, j, k, m) -> None:
        """A free page moved, onto a held name or a free one, copied, deleted, put back, edited, written."""
        if not self.plan["cite"]:
            return
        there = [p for p in PAGES if (c.path / p).exists()]
        away = [p for p in PAGES if p not in there]
        how, past = k % 10, self.past.setdefault("pages", [])
        op = ("", "", "crlf", "blank", "sub", "word")[m % 6]
        def out(text):
            if op == "word":
                return text.replace("leans", "stands") if "leans" in text else text.replace("stands", "leans")
            return edited(text, op, m) if op else text
        if how == 9 or not there:
            if away:
                c.write(away[0], page(random.Random(i), self.tag()))
                self.done(c, f"{c.name}: new page {away[0]}")
            return
        a = there[i % len(there)]
        if how in (0, 1, 2) and len(there) > 1:
            b = [p for p in there if p != a][j % (len(there) - 1)]
            text = c.read(a)
            past.append((b, c.read(b)))
            if how:
                c.git("rm", "-q", b)
                self.done(c, f"{c.name}: delete page {b}")
            c.git("rm", "-q", a)
            c.write(b, out(text))
            return self.done(c, f"{c.name}: page {a} onto {b} {op}")
        if how in (3, 4) and away:
            b, text = away[j % len(away)], c.read(a)
            if how == 3:
                c.git("rm", "-q", a)
            c.write(b, out(text))
            return self.done(c, f"{c.name}: page {a} {'moved' if how == 3 else 'copied'} to {b} {op}")
        if how == 5:
            past.append((a, c.read(a)))
            c.git("rm", "-q", a)
            return self.done(c, f"{c.name}: delete page {a}")
        if how in (6, 7) and past:
            b, text = past[i % len(past)]
            if not (c.path / b).exists():
                c.write(b, out(text))
                self.done(c, f"{c.name}: page {b} put back {op}")
            return
        c.write(a, out(c.read(a)))
        self.done(c, f"{c.name}: page {a} edited {op}")''')
r('''        key = KEYS[k % 3]
        old = c.config()["registries"][key]["prefix"]''','''        key = KEYS[k % 3]
        if self.plan["cite"] and key == "notes":
            return
        old = c.config()["registries"][key]["prefix"]''')
r('''        if key != "notes" and op in ("crlf", "blank"):''','''        if key == "jobs" and op == "retitle":
            op = "sub"
        if key != "notes" and op in ("crlf", "blank"):''')
r('''by_place.get(Path(e["path"]).name if where.kind == "directory" else n)''','''by_place.get(e["path"][len(where.path) + 1:] if where.kind == "directory" else n)''')
r('''        coordinate = c.git("rev-parse", "origin/main")
        rev =''','''        coordinate = c.git("rev-parse", "origin/main")
        self.cited(c, tree, answer, coordinate, overlay, label)
        rev =''')
r('''    _bases: dict = {}
''','''    _bases: dict = {}
    _oldies: dict = {}

    def cited(self, c, tree, answer, coordinate, overlay, label) -> None:
        """E-CITE-FROM: never where the baseline held the file, or the row; always on a citing line no commit up to it ever held."""
        if not self.plan["cite"] or "notes" not in answer["baselines"]:
            return
        base = self.bases(c, "notes", coordinate)
        if base is None:
            return
        slot = (str(self.root), base)
        norm = lambda t: t.replace("JAB-", "JOB-").replace("ITEN-", "ITEM-").rstrip("\\r")
        if slot not in self._oldies:
            at = model.Tree(c.path, base)
            paths = c.git("ls-tree", "-r", "--name-only", base).split("\\n")
            files = {model.canon(d or b"") for d in model.batch(c.path, [f"{base}:{p}" for p in paths])}
            rows_ = {}
            for key in KEYS[1:]:
                rows_[key] = {model.canon(d.data) for d in at.docs(model.placement(at.config(), key, tuple(PREFIXES[key])))}
            log = c.git("log", "-p", "-m", "--format=", "--no-renames", base)
            self._oldies[slot] = files, rows_, {norm(x[1:]) for x in log.split("\\n") if x[:1] in "+-" and "NOTE-1" in x}
        files, rows_, lines = self._oldies[slot]
        now = model.Tree(c.path, {"default": coordinate}.get(tree, tree), overlay)
        refused = {tuple(e["location"].rsplit(":", 2)[:2]) for e in answer["errors"] + answer.get("unfinished", []) if e["code"] == "E-CITE-FROM"}
        spans = {}
        for key in KEYS[1:]:
            where = model.placement(now.config(), key, tuple(PREFIXES[key]))
            for d in now.docs(where):
                spans.setdefault(where.path, []).append((d.line, d.line + len(d.data.rstrip().split(b"\\n")) - 1, model.canon(d.data) in rows_[key], d.place))
        for path, line in refused:
            if model.canon(now.read(path)) in files:
                self.broke("cite-a", f"{label}{c.name}, {tree}: {path}:{line} refused E-CITE-FROM, its file is one the baseline {base[:12]} held")
            for a, b, same, place in spans.get(path, ()):
                if a <= int(line) <= b and same:
                    self.broke("cite-a", f"{label}{c.name}, {tree}: {path}:{line} refused E-CITE-FROM, its row {place} is one the baseline held")
        if tree == "worktree":
            return
        self.stats["cite: refused"] += len(refused)
        one = (self.bound.get("notes") if False else c.entries("notes", tree)).get(1)
        if one is None:
            self.stats["cite: NOTE-1 not bound"] += 1
            return
        places = [*PAGES, *spans]
        for path in places:
            data = now.read(path)
            for n, text in enumerate((data or b"").decode().split("\\n"), 1):
                if "NOTE-1" not in text or (path, str(n)) in refused:
                    continue
                whole = model.canon(data) in files
                row = any(a <= n <= b and same for a, b, same, _ in spans.get(path, ()))
                self.stats["cite: passes, " + ("its file is old" if whole else "its row is old" if row else "its line is old")] += 1
                if norm(text) not in lines:
                    self.broke("cite-b", f"{label}{c.name}, {tree}: {path}:{n} passes, a citing line no commit up to the baseline {base[:12]} held: {text!r}")
''')
r('''                if ids != full or bare(theirs) != bare(ours):''','''                from_ = lambda a: sorted(e["location"] for e in a.get("errors", []) + a.get("unfinished", []) if e["code"] == "E-CITE-FROM")
                if ids == full and "errors" in theirs and "errors" in ours and from_(theirs) != from_(ours):
                    self.broke("cite-c", f"{who} on {tree} refuses E-CITE-FROM {from_(theirs)}, the full one {from_(ours)}")
                if ids != full or bare(theirs) != bare(ours):''')
r('''"storage": 1, "prefix": 1, "sync": 3}''','''"storage": 1, "prefix": 1, "sync": 3, "archive": 9, "page": 12}''')
r('''            "horizon": not born and draw.random() < 0.5}''','''            "horizon": not born and draw.random() < 0.5, "mode": draw.randrange(4), "cite": draw.random() < 0.6}''')
open("gen7.py","w").write(s)
s=open("gen7.py").read()
r('''    act = lambda who: [who, draw.choices(list(ACTS), list(ACTS.values()))[0], *num()]''','''    many = {**ACTS, "page": 40, "row": 14, "edit": 4, "move": 5} if seed % 2 else ACTS
    act = lambda who: [who, draw.choices(list(many), list(many.values()))[0], *num()]''')
r('''draw.randint(1, 4))]
        if draw''','''draw.randint(2, 6) if seed % 2 else draw.randint(1, 4))]
        if draw''')
r('''"cite": draw.random() < 0.6}''','''"cite": draw.random() < 0.6 or seed % 2 == 1}''')
r('''    began, failures, stats, ran =''','''    from tessr.citations import rollout
    asked, tally = rollout._unedited, Counter()

    def counted(*args):
        out = asked(*args)
        tally["cite: blame left refused, asked of the text"] += len(args[7])
        tally["cite: of these spared as unedited"] += len(out)
        return out
    rollout._unedited = counted
    began, failures, stats, ran =''')
r('''    print(f"\\npart {a.part}:''','''    stats += tally
    print(f"\\npart {a.part}:''')
r('''        landed_readers(probe=True)''','''        landed_readers(probe=True)''',0) if False else None
open("gen7.py","w").write(s)
