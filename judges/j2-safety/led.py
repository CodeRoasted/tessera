from mem import *
world=new()
try:
    sc=cited(world,[]); V,K=int(sys.argv[1]),int(sys.argv[2])
    g=lambda *a:world.git(sc.pub_remote,*a)
    refs=[l.split() for l in g('for-each-ref').splitlines()]; print([r[2] for r in refs])
    ref='refs/tessera/alloc/adr'; e=g('show',ref+':entries'); print(repr(e), g('ls-tree',ref))
    s=S(world,sc); s.cur=ref.encode()+b'^0'
    old=e.encode()+b"\n" if not e.endswith("\n") else e.encode(); oid='0'*39+'1'
    for v in range(V): s.commit([(b'entries',s.blob(old+"".join(f"{i+100}\tactive\tADR-{i+100}-{v}.md\t{oid}\n" for i in range(K)).encode()))],ref=ref.encode())
    s.commit([(b'entries',s.blob(old))],ref=ref.encode())
    s.cur=b"refs/heads/main^0"; s.done(); fix(world,sc,label=f'ledger V={V} K={K}'); print(log(world,sc)[-600:])
finally: world.stop_all()
