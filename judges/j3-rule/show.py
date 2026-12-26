import re,sys
s=open(sys.argv[1]).read(); print(s[-60:])
for b in re.split(r"\n_{3,} (?=test_)",s)[1:]:
    if re.match(sys.argv[2],b): print("==",re.sub(r"\n\[gw.*\n|-{5,}.*\n","\n",b)[:int(sys.argv[3])])
