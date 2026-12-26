exec(open('/tmp/claude-0/s/575538055764/scratchpad/judge-safety/wy.py').read().split("note=")[0])
from support.foreign_history import *
try:
    for how in ("control","emptied","deleted object id garbage"):
        shutil.rmtree(root/'r'); (root/'r').mkdir(); world=World(root/'r',root/'t')
        s=cited(world,[Step([SECOND, Section(5,"Fifth")]), MOVED])
        world.git(s.pub,"commit","-q","--amend","-m","same tree, another commit"); fh.advanced(world,s,[],force=True)
        store=fh.git_dir(world,s.priv)/fh.STORE
        print(how, subprocess.run(['git','for-each-ref'],cwd=store,capture_output=True,text=True,env={**os.environ,'GIT_DIR':'.'}).stdout.count('\n'),'refs; loose:',[str(p.relative_to(store)) for p in (store/'refs').rglob('*') if p.is_file()], 'packed', (store/'packed-refs').exists())
        ref=store/'refs/tessera/previous/tessera/tip'
        if how!="control": ref.parent.mkdir(parents=True,exist_ok=True); ref.write_text("" if how=="emptied" else "zzz\n")
        r=world.tessr(s.priv,"fix"); print('  ',r.code,r.out[:120],r.err[:420])
finally: world.stop_all()
