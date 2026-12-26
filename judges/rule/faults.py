import subprocess, sys, re, os
os.chdir("/tmp/claude-0/s/575538055764/scratchpad")
H="rule/ref/src/tessr/citations/foreign_history.py"; V="rule/ref/src/tessr/engine/service.py"
ONE="if (x.title, x.rooted_body) != (y.title, y.rooted_body) and (x.title, x.body) in left: continue"
JOIN="if x.title == y.title or (x.rooted_body == y.rooted_body and not x.empty) or (x.title, y.title, x.body) in conf:"
END="    if not {t for t, _ in left} & had:"
R="random or "
NEW="if (x.title, x.rooted_body) != (y.title, y.rooted_body) and (y.title, y.rooted_body) in others[o]: continue"
F=[
("rule 2 before rule 1",ONE,"if (x.title, x.body) in left: continue",R+"shows_to_be_one"),
("rule 2 missing",ONE,"",R+"more_than_one or dropped"),
("rule 2 reads the title alone",ONE,"if (x.title, x.rooted_body) != (y.title, y.rooted_body) and x.title in {t for t, _ in left}: continue",R+"shows_to_be_one"),
("rule 2 leaves out drop lines","for s in steps if s.source == a and s.target != a}","for s in steps if s.source == a and s.target not in (a, None)}","dropped or more_than_one"),
("rule 3 missing",JOIN,JOIN.replace("x.title == y.title or ",""),R+"shows_to_be_one"),
("rule 4 missing",JOIN,JOIN.replace("(x.rooted_body == y.rooted_body and not x.empty) or ",""),R+"shows_to_be_one"),
("rule 4 joins empty bodies",JOIN,JOIN.replace(" and not x.empty",""),R+"more_than_one"),
("rule 5 missing",JOIN,JOIN.replace(" or (x.title, y.title, x.body) in conf",""),R+"shows_to_be_one"),
("rule 5 leaves out the body",JOIN,JOIN.replace("(x.title, y.title, x.body) in conf","(x.title, y.title) in {c[:2] for c in conf}"),R+"more_than_one"),
("one step of rule 6 refuses, whatever joins",JOIN,"if not ("+JOIN[3:-1]+"): return 'more than one section stood at ' + a\n        if True:",R+"shows_to_be_one"),
("a version is one of all of its title",JOIN,"for q in live:\n            if live[q].title == x.title: par[root(q)] = root(o)\n        "+JOIN,R+"more_than_one"),
("a section that left and came back is two, whatever bytes","    if not live and","    if any(versions(p) and not versions(c) and any(versions(q) for _, k, q, _ in edges if q != p and versions(q) == versions(p)) for _, _, p, c in edges): return 'more than one section stood at ' + a\n    if not live and","shows_to_be_one"),
("the titles are not followed through confirm lines","    while (more :=","    while False and (more :=",R+"shows_to_be_one"),
("one confirm line is followed","    while (more := {t2 for t1, t2, _ in conf if t1 in had}) - had: had |= more","    had |= {t2 for t1, t2, _ in conf if t1 in had}","shows_to_be_one"),
("any confirm line is followed","    while (more := {t2 for t1, t2, _ in conf if t1 in had}) - had: had |= more","    had |= {t2 for t1, t2, _ in conf}","does_not_tell"),
("no line need name the section",END,"    if False:",R+"does_not_tell"),
("a line with no body tells","s.body is None and","False and",R+"does_not_tell"),
("a version with a form error is not read","                for data in datas:\n","                for data in datas:\n                    if identity.node_table(data, parsed.entry_id, reg.form, reg.slugs, row=reg.is_file).errors: continue\n","more_than_one or shows_to_be_one"),
("a version with a form error refuses","                for data in datas:\n","                for data in datas:\n                    if identity.node_table(data, parsed.entry_id, reg.form, reg.slugs, row=reg.is_file).errors: raise Unproven('form error')\n","shows_to_be_one"),
("two in one version: the first counts","if len(found) > 1:","if False:",R+"more_than_one or row"),
("the first parents alone",'"log", "--full-history", "--format','"log", "--first-parent", "--format',R+"more_than_one"),
("history simplified",'"log", "--full-history", "--format','"log", "--format',R+"more_than_one"),
("the tip's path alone","                if any(o[1:]) != any(n[1:]) and parent:","                if False:","path"),
("one exact move is followed","            if more <= paths: break\n            paths |= more","            paths |= more\n            edges = _edges(root, until, sorted(paths)); break","path"),
("the Ledger's present place alone",'git.check("rev-list", head)','git.check("rev-list", "-1", head)',"path"),
("the Ledger's first parents alone",'git.check("rev-list", head)','git.check("rev-list", "--first-parent", head)',"path"),
("the cited prefix alone","prefixes = {parsed.prefix, *","prefixes = {parsed.prefix} or {","former_prefix"),
("the tip's row key alone","            keys.add(","            ({None}).add(","row"),
("every row is read","for r in (*table.rows, *table.duplicates) if r.key in keys","for r in (*table.rows, *table.duplicates)","row"),
("a second row of a key is not read","(*table.rows, *table.duplicates)","table.rows","row"),
("the whole storage compared",'{k: (r.get("storage") or {}).get(k) for k in ("kind", "path")}','r.get("storage")',"configuration_that"),
("the whole Registry compared",'r.get("document"), r.get("rows"))',"r)","configuration_that"),
("the whole configuration compared",'return [(c.get("project", {}).get("slugs"),','return [(c,',"configuration_that"),
("slugs not compared",'c.get("project", {}).get("slugs")','0',"stood_under"),
("document not compared",'r.get("document"), r.get("rows")','r.get("rows")',"stood_under"),
("rows not compared",'r.get("document"), r.get("rows")','r.get("document")',"row"),
("kind not compared",'("kind", "path")','("path",)',"stood_under"),
("path not compared",'("kind", "path")','("kind",)',"stood_under"),
("file_name compared",'("kind", "path")','("kind", "path", "file_name")',"configuration_that"),
("a commit that declares no Registry counts","        if not declared[c]: return []\n","","configuration_that"),
("a configuration that does not parse stops all","    except ValueError: return {}","    except ValueError: raise Unproven('unparsable')","configuration_that"),
("an unparsable configuration counts as the tip's","return facts(_toml(read(b))) if b else []","return (facts(_toml(read(b))) or (today if not _toml(read(b)) else [])) if b else []","configuration_that"),
("the step of another Address missing",NEW,"",R+"more_than_one or row"),
("... reads the title alone",NEW,NEW.replace("(y.title, y.rooted_body) in others[o]","y.title in {t for t, _ in others[o]}"),R+"shows_to_be_one"),
("... reads the body alone",NEW,NEW.replace("(y.title, y.rooted_body) in others[o]","y.rooted_body in {t for _, t in others[o]}"),R+"shows_to_be_one"),
("... reads the document after the commit",NEW,NEW.replace("others[o]","others[n]"),R+"shows_to_be_one or more_than_one"),
("... comes after confirm",NEW,NEW.replace(": continue"," and (x.title, y.title, x.body) not in conf: continue"),R+"more_than_one"),
("... comes before same title and body",NEW,"if (y.title, y.rooted_body) in others[o]: continue",R+"shows_to_be_one"),
("... reads every row","                for data in datas:\n","                for w in (table.rows if reg.is_file else ()): others.setdefault(b, set()).update((n.title, n.rooted_body) for n in identity.node_facts(view.git, read(b)[w.start:w.end], parsed.entry_id, reg) or [] if n.address != a)\n                for data in datas:\n","row"),
("... unless a line took it",NEW,NEW.replace(": continue"," and (x.title, x.body) in left: continue"),R+"more_than_one"),
]
only=sys.argv[1:]
for i,(name,a,b,k) in enumerate(F):
    if only and str(i) not in only: continue
    t=open(H).read()
    if t.count(a)!=1: print(i,"NOT APPLIED",name,t.count(a),flush=True); continue
    open(H,"w").write(t.replace(a,b))
    try: subprocess.run(["rule/run.sh","ref","-k",k],capture_output=True)
    finally: open(H,"w").write(t)
    log=open("rule/ref.log").read()
    names=[re.sub(r".*::test_","",l) for l in log.splitlines() if l.startswith("FAILED")]
    print(f"{i} {name} => {len(names)} red; {log.splitlines()[-1]}",flush=True)
    for n in names: print("    ",n[:210],flush=True)
    if "E-ENGINE-INTERNAL" in log: print("     INTERNAL", re.findall(r"\w+Error: [^|\\]{0,80}",log)[:2],flush=True)
