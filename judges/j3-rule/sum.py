import re,sys,collections
for f in sys.argv[1:]:
    c=collections.Counter(); k=collections.Counter()
    for l in open(f):
        m=re.match(r"RESULT seed \d+ (\w+): (\d+) offered.*oracle proves (\d+), fix wrote (\d+) .*WRONG (\d+) LOST (\d+)",l)
        if m: c.update(seeds=1,offered=int(m[2]),proves=int(m[3]),wrote=int(m[4]),wrong=int(m[5]),lost=int(m[6])); k[m[1]]+=1
    print(f,dict(c),dict(k))
