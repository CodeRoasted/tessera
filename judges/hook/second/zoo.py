"""Each code made to stand in HEAD, by files alone; then a commit of another file, one that adds a key, and one that removes an unrelated document: what the hook refuses of what was there before."""
from h9 import *
A2 = rec(1, A, B)
F = '[registries.rules]\nprefix = "RUL"\ntitle = "R"\ncounter_start = 1\n[registries.rules.storage]\nkind = "file"\npath = "docs/rules.md"\n[registries.rules.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n[registries.rules.document]\nkind = "markdown"\n[[registries.rules.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\n'
S = '[registries.adr.shape]\n'
base = {"docs/rules.md": "# R\n\n## RUL-1 — One\n\nx\n", "docs/adr/REC-3.md": rec(3, A), "z.txt": "1\n", "u.md": "# U\n"}
def zoo():
    c = cf(extra=F); K = lambda **k: {REG: cf(extra=k.pop("extra", "") + F, **k)}
    yield "UNKNOWN PADDED SECTION LINK ANCHOR", {"a.md": "See REC-9, REC-1.7. REC-0001.\n\nA [l](gone.md), [m](u.md#q).\n"}
    yield "FORM label order", {"docs/adr/REC-1.md": rec(1, A, B).replace("## 2.", "## 1.")}
    yield "FORM label order, cited", {"docs/adr/REC-1.md": rec(1, A, B).replace("## 2.", "## 1."), "a.md": "See REC-1.1.\n"}
    yield "FORM-ROWS", {"docs/rules.md": base["docs/rules.md"] + "\n## RUL-1 — Two\n\ny\n", "a.md": "See RUL-1.\n"}
    yield "rows key gone", {"docs/rules.md": "# R\n", "a.md": "See RUL-1.\n"}
    yield "rows file gone", {"docs/rules.md": None}
    yield "names file gone", {"docs/n1.md": None}
    yield "NAME-SHAPE", {"docs/n1.md": NH + "| x | y |\n| REC-5 | y |\n|  | y |\n| engine | z |\n"}
    yield "MOVES lines", {MOV: "bad\nrelink\tREC-1\tdocs/adr/none.md\nrelink\tREC-1\tdocs/adr/none.md\nconfirm\tREC-1.1\tA\tB\n<<<<<<< a\nx\n=======\n>>>>>>> b\n"}
    yield "MOVES drafting", {MOV: "drafting\n"}
    yield "IGNORE defects", {IGN: ig(("E-LINK-TARGET", "a.md", None, 1), ("E-CITE-UNKNOWN", "a.md", "REC-9", 1), ("E-CITE-UNKNOWN", "a.md", "REC-9", 1))}
    yield "IGNORE unparsable", {IGN: "x = [\n"}
    yield "IGNORE schema key", {IGN: "schema = 1\n[[ignore]]\ncode = 1\n"}
    yield "DIRECTIVES", {"a.md": "x <!-- tessr:ignore r -->\n\nSee REC-9 <!-- tessr:ignore -->\n\n<!-- tessr:ignore-next-line z -->\n"}
    yield "UNBOUND UNREGISTERED PORTABLE", {"docs/adr/REC-3.md": None, "docs/adr/Q.md": "# Q\n", "docs/adr/q.md": "# q\n", "docs/adr/a:b.md": "# w\n", "docs/adr/REC-3x.md": "# e\n"}
    yield "CONFLICT", {"a.md": "<<<<<<< a\nx\n=======\ny\n>>>>>>> b\n"}
    yield "ENTRY-NAME", {"docs/adr/REC-3.md": A2.replace("REC-1", "REC-3"), "docs/adr/REC-8.md": rec(8, X)}
    yield "exact move onto another number", {"docs/adr/REC-3.md": None, "docs/adr/REC-7.md": rec(3, A)}
    yield "SHAPE all", {**K(shape=S + 'max_lines = 3\nmax_sections = 1\nmax_bytes = 9\nsection_max_bytes = 3\nheadings = "closed"\n[[registries.adr.shape.sections]]\ntitle = "Zed"\n[[registries.adr.shape.fields]]\nname = "Status"\n')}
    yield "CONFIG semantic: two prefixes one spelling", {REG: c.replace('prefix = "RUL"', 'prefix = "REC"')}
    yield "CONFIG unread key", {REG: c + '[mcp]\nbogus = 1\n'}
    yield "CONFIG unparsable", {REG: c + "x = [\n"}
    yield "CONFIG schema of a newer tool", {REG: c.replace("schema = 15", "schema = 99")}
    yield "CONFIG unknown key", {REG: c.replace('title = "D"', 'title = "D"\nfoo = 1')}
    yield "SCOPE undeclared", {REG: c.replace('name = "x"', 'name = "x"\nscope = "me"') + '', "a.md": "See lib::LIB-1.\n"}
    yield "SCOPE never fetched", {REG: c.replace('name = "x"', 'name = "x"\nscope = "me"') + '[scopes.lib]\nurl = "/nowhere/lib.git"\n', "a.md": "See lib::LIB-1.\n"}
    yield "CITE-FROM", {**K(shape=S + 'cited_from = ["rules"]\n'), "a.md": "See REC-1.\n"}
    yield "former prefix", {**{REG: c.replace('prefix = "REC"', 'prefix = "DEC"')}, "a.md": "See REC-1.\n"}
    yield "debt folder, twice, gone", {**K(cite='debt = ["docs", "gone.md", "u.md"]\n')}
    yield "registry undeclared, files stay", {REG: cf(), "a.md": "See RUL-1.\n"}
    yield "registry declared, not converged", {REG: c + '[registries.pp]\nprefix = "PP"\ntitle = "P"\ncounter_start = 1\n[registries.pp.storage]\nkind = "directory"\npath = "docs/pp"\n', "docs/pp/PP-2.md": "# P\n", "a.md": "See PP-1.\n"}
    yield "registry declared, undecided", {REG: c + '[registries.pp]\nprefix = "PP"\ntitle = "P"\ncounter_start = 1\n[registries.pp.storage]\nkind = "directory"\npath = "docs/pp"\n', "docs/pp/x.md": "# P\n", "a.md": "See PP-1.\n"}
def main():
    part = [int(x) for x in only] or [0, 1]; allc = set()
    for i, (name, files) in enumerate(zoo()):
        if i % part[1] != part[0]: continue
        try:
            for landed in (True, False):
                r = R({REG: cf(extra=F), "docs/n1.md": NH + "| Rod | x |\n", "docs/n2.md": NH, "docs/adr/REC-1.md": A2, "docs/adr/REC-2.md": rec(2, X), "a.md": "x\n", **base}, False, "zoo")
                if not landed: r.git("checkout", "-q", "-b", "t")
                r.write(files); r.commit("bad"); h = r.check("HEAD"); allc |= {e["code"] for e in h["errors"]}
                print(f"## {name} | {'main' if landed else 'topic'} | HEAD exit {h['exit']} {sorted({e['code'] for e in h['errors']})}")
                for act, w in (("another file", {"z.txt": "2\n"}), ("a new document cites", {"new.md": "See REC-2.\n"}), ("a key", {REG: (r.read(REG) or "").replace('title = "D"', 'title = "E"')})):
                    r.write(w); r.git("add", "-A"); f, k = r.check("staged"), r.check("staged", True); _, _, exp, _, why = judge(r); miss, extra = differ(k, exp)
                    print(f"   {act}: full {len(f['errors'])} exit {f['exit']}; hook exit {k['exit']}", [(e["code"], e["location"][:60]) for e in k["errors"]][:5], f"({why})" if why else "", ("!!! miss " + str([x[:2] for x in miss]) if miss else ""), ("!!! extra " + str([x[:2] for x in extra]) if extra else "")); r.git("reset", "-q", "--hard"); r.git("clean", "-fdq")
                r.close()
        except Exception as e: import traceback; print("!!", name); traceback.print_exc(limit=-3, file=sys.stdout)
    print("codes", sorted(allc))
if __name__ == "__main__": main()
