import subprocess, sys, os, time, re
from pathlib import Path
R=Path('/tmp/claude-0/s/575538055764/scratchpad/judge-safety/repo-f'); FH='src/tessr/citations/foreign_history.py'; CLI='src/tessr/doors/cli.py'; SV='src/tessr/engine/service.py'; EN='src/tessr/engine/engine.py'
F={
'endgit': (FH,'                        gitio._end_tree(proc)\n                        if','                        proc.kill()\n                        if',0),
'shallowcheck': (FH,"if (self.path / \"shallow\").exists():","if False:",0),
'perscope': (FH,"self.answers.update(_answers(self.folder, source, until, held) if free","self.answers.update(_answers(self.folder, source, time.monotonic() + READ_SECONDS, held) if free",0),
'waitforever': (FH,"held.lock.acquire(timeout=READ_SECONDS)","held.lock.acquire()",0),
'waitnotcounted': (FH,"        free = held.lock.acquire(timeout=READ_SECONDS)\n","        free = held.lock.acquire(timeout=READ_SECONDS)\n        until = time.monotonic() + READ_SECONDS\n",0),
'nolock': (FH,"        held = scopes.slot(self.folder)\n","        held = scopes.Slot()\n",0),
'rawgitwords': (FH,"_unread(scope, escaped(str(unread)))","_unread(scope, str(unread))",0),
'nologline': (FH,"        print(f\"tessr engine {os.getpid()}: the read of","        str(f\"tessr engine {os.getpid()}: the read of",0),
'exit0error': (FH,"gitio._unanswered(args, Completed(proc.returncode, b\"\", said)) or len(said) == SAID_BYTES","proc.returncode != 0",0),
'ledgerlistmissing': (FH,"                raise _Unread(MISSING)\n        return found","                pass\n        return found",0),
'sizelimit': (FH,"if int(size) > CONTENT_BYTES:","if False:",0),
'cutcontents': (FH,"if len(data) != int(size) or out.read(1) != b\"\\n\":","if out.read(1) and False:",0),
'cutlist': (FH,"        if rest:\n            raise _Unread(CUT_SHORT)\n","",0),
'lazyfetch': (FH,'"GIT_NO_LAZY_FETCH": "1", ','',0),
'nointerrupt': (FH,"                                    _interrupt(thread)","                                    pass",0),
'samememory': (EN,"            progress.memory = gitio.Memory()\n            answer = serve()","            answer = serve()",0),
'keepleft': (FH,"        if folder.exists():\n            remove_tree(folder)\n        folder.mkdir(parents=True)","        folder.mkdir(parents=True, exist_ok=True)",0),
'movedproved': (FH,"self.answers.get(offer, _unread(offer.scope, MOVED_MEANWHILE))","self.answers.get(offer)",0),
'onewatch': (FH,"watch=scopes.Watch(self.packet, self.pack, self.until, self.held, None))",")",0),
'rawtitles': (FH,"f'\"{escaped(title)}\"' for title in","f'\"{title}\"' for title in",0),
'rawcandidate': (FH,'"title": escaped(title)','"title": title',0),
'prompt': (FH,'gitio.NONINTERACTIVE_ENV: "never",','',0),
'latemodes': (FH,'after if new.startswith("100") else None','after if new != "000000" else None',0),
'debtexit': (CLI,"any(not item[\"debt\"] for item in payload[\"unproved\"])","payload[\"unproved\"]",0),
'plural': (CLI,"'more citation', 'more citations'","'more citations', 'more citations'",0),
'linefeed': (FH,"""if any("\\n" in path for path in at):""","if False:",0),
'maint': (FH,'"--no-auto-maintenance", ','',0),
}
which=sys.argv[1].split(','); sel=sys.argv[2:]
for n in which:
    p,o,w,_=F[n]; f=R/p; s=f.read_text(); assert s.count(o)==1,(n,s.count(o)); f.write_text(s.replace(o,w))
    t=time.time()
    try:
        r=subprocess.run(['timeout','580','pytest','-q','-n','6','--dist','worksteal','-p','no:cacheprovider','--tb=no','-rf','-x',*sel],cwd=R,env={**os.environ,'PYTHONPATH':str(R/'src')},capture_output=True,text=True)
    finally: f.write_text(s)
    L=[l[:170] for l in r.stdout.splitlines() if l.startswith('FAILED') or ' passed' in l or 'rror' in l]
    print(f'## {n} rc={r.returncode} {time.time()-t:.0f}s',*L,sep='\n   ',flush=True)
