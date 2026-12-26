import subprocess,sys,os
B="/tmp/claude-0/s/575538055764/scratchpad/j2-rule/mut"; H=B+"/src/tessr/citations/foreign_history.py"
F=[
("K1 relink lines written in a former prefix",'(entry := cited(current(entry_id)))','(entry := cited(entry_id))'),
("K2 section lines written in a former prefix",'source = current(step.source)','source = step.source'),
("K3 bodies compared unrooted",'node.rooted_body, granted(node.title), node.body','node.body, granted(node.title), node.body'),
("K4 a symbolic link is a document",'mode.startswith("100")','(mode.startswith("100") or mode == "120000")'),
("K5 exact moves against the first parent only",'for commit, parent in commits]','for commit, parent in commits[:1]]'),
("P1 exact moves not followed on from a path they led to",'            done |= fresh\n            paths = paths | groups.keys()','            done |= paths | groups.keys()\n            self._walk(paths | groups.keys())\n            break'),
("P2 a commit compared with its last parent alone",'for parent in set(parents):','for parent in parents[-1:]:'),
("P3 sections read where the prefix is not declared",'] if forms[state[0]] else []','] if True else []'),
("P4 an Address given twice left out of what the parent held",'entry.registry, every=True)','entry.registry)'),
("P5 the second row of a key not read",'(*table.rows, *table.duplicates)','table.rows'),
("P6 another form alone does not stop a proof",'entry.lines.get(address, ())) or otherwise','entry.lines.get(address, ()))'),
("P7 confirm lines followed one step",'        pending += more\n','        pending = []\n'),
("P8 step 3 reads the title alone",'(old.named, old.recorded) in taken','old.named in {title for title, _ in taken}'),
("P9 one empty body is as good as another",'old.body == new.body and not old.empty','old.body == new.body'),
("P10 step 3 before step 1",'        if (old.title, old.body) == (new.title, new.body):\n            return True\n        if (new.title, new.body) in before.held or','        if (old.named, old.recorded) in taken and old != new or old == new and (old.named, old.recorded) in taken:\n            return False\n        if (old.title, old.body) == (new.title, new.body):\n            return True\n        if (new.title, new.body) in before.held or'),
("P11 an exact move seen only where a read path goes",'any((before[index] is None) != (after[index] is None) for index in at)','any(before[index] is not None and after[index] is None for index in at)'),
("P12 an executable file is no document",'mode.startswith("100")','mode == "100644"'),
("P13 joined exact moves keep no earlier group",'moved = moved.union(*(groups[path] for path in moved & groups.keys()))','moved = set(moved)'),
("P14 the row key of a relink line not read",'entry.places.add((file, key or None))','entry.places.add((file, None))'),
("P15 locators of the Ledger's tip alone",'"--root", "--raw", "--no-abbrev",\n                                 "--no-renames", "-z", "--format=tformat:%H", refs[key]','"--root", "--raw", "--no-abbrev", "-1",\n                                 "--no-renames", "-z", "--format=tformat:%H", refs[key]'),
("P16 joined Ledger histories read through their first parent",'"--full-history", "--diff-merges=separate", "--root"','"--first-parent", "--diff-merges=separate", "--root"'),
("P17 the title of a line with no body not looked up",'if line.body is None and len(bodies.get(line.title, ())) > 1:','if line.body is None and len(leaving) > 1 and len(bodies.get(line.title, ())) > 1:'),
("P18 a confirm line without its body",'(old.named, new.named, old.recorded) in confirmed','(old.named, new.named) in {found[:2] for found in confirmed}'),
("P19 a version at two paths: one alone kept",'names[place] = holding[0][0].name if len(holding) == 1 else place[0]','names = {} if len(names) > 2 else names\n                names[place] = holding[0][0].name if len(holding) == 1 else place[0]'),
("P20 a section line to another title at its own Address leaves it",'current(step.target) != source','step.target != step.source or step.source_title != step.target_title and step.target is None'),
("P21 Addresses compared with their case",'address.lower() for address in entry.offers','address for address in entry.offers'),
("P22 a form that changed while the file stood without the row passes",'if found and any(form != now','if found and not entry.registry.is_file and any(form != now'),
("P23 a former prefix's configurations are not read",'if prefix in (entry.registry.prefix, *entry.registry.former)]','if prefix in (entry.registry.prefix,)]'),
("P24 slugs left out of the form",'[(one["prefix"], (slugs, one.get("document")','[(one["prefix"], (None, one.get("document")'),
]
if __name__=="__main__":
    env={**os.environ,"PATH":"/opt/tv/bin:"+os.environ["PATH"],"PYTHONPATH":B+"/src"}
    src=open("/tmp/claude-0/s/575538055764/scratchpad/wt-j2-rule/src/tessr/citations/foreign_history.py").read(); t=os.environ.get("T","tests/citations/test_foreign_history_rule.py").split()
    for n,a,b in F:
        if len(sys.argv)>1 and n.split()[0] not in sys.argv[1:]: continue
        if src.count(a)!=1: print("NOT APPLIED",n,src.count(a),flush=True); continue
        open(H,"w").write(src.replace(a,b))
        try:
            r=subprocess.run(["timeout","200","pytest",*os.environ.get("X","-x").split(),"-q","-p","no:cacheprovider","-n","6","--dist","worksteal","--tb=line","-rf",*t],cwd=B,env=env,capture_output=True,text=True)
        finally: open(H,"w").write(src)
        red=[l.split("::")[-1][:150] for l in r.stdout.splitlines() if l.startswith("FAILED")]
        print("RED     " if red else "SURVIVES",n,"|",r.stdout.splitlines()[-1:],*red[:2],sep="  ",flush=True)
