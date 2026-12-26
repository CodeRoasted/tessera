exec(open('/tmp/claude-0/s/575538055764/scratchpad/judge-safety/wy.py').read().split("note=")[0])
os.environ['JOUT']=str(J/'out_bombs.txt'); open(os.environ['JOUT'],'w').close()
sys.path.insert(0,str(J/'repo-y/tests/citations'))
import test_judge_a as A
for fn,n in (('test_tree_bomb','7'),('test_many_copies_one_commit','8000'),('test_pairs','4000'),('test_pairs','900')):
    os.environ['JN']=n; world.stop_all(); shutil.rmtree(root/'r'); (root/'r').mkdir(); world=World(root/'r',root/'t')
    try: getattr(A,fn)(world)
    finally: world.stop_all()
