from stop2 import *
world=new()
try:
    sc=base(world); r=world.tessr(sc.priv,'check'); print(r.err[:1500])
    for v in (["mint","adr","Two"],):
        print(world.tessr(sc.priv,*v).out)
finally: world.stop_all()
