exec(open('/tmp/claude-0/s/575538055764/scratchpad/judge-safety/wy.py').read().split("note=")[0])
os.environ['JOUT']=str(J/'out_big.txt'); open(os.environ['JOUT'],'w').close()
sys.path.insert(0,str(J/'repo-y/tests/citations'))
import test_judge_a as A
for fn,n in (('test_titles_big','1'),):
    os.environ['JN']=n; world.stop_all(); shutil.rmtree(root/'r'); (root/'r').mkdir(); world=World(root/'r',root/'t')
    try: getattr(A,fn)(world)
    finally: world.stop_all()
