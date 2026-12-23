import cProfile,pstats,sys,os
sys.argv=["gen.py","--build","/home/user/lab/verdict2/full","--seeds","7400000:7400003","--seconds","40","--quick"]
import gen
p=cProfile.Profile(); p.enable()
try: gen.main()
finally: p.disable(); pstats.Stats(p).sort_stats("tottime").print_stats(14)
