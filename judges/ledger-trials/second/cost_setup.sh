set -euo pipefail
. /dev/shm/p5-judge2/lib.sh; echo $D > /dev/shm/p5-judge2/costdir
for x in n o; do
 git init -q --bare $D/$x.git; git --git-dir=/home/user/tessera/.git push -q $D/$x.git be154a71:refs/heads/main 2>/dev/null
 git --git-dir=/opt/numbers/ledgers.git push -q $D/$x.git 'refs/tessera/*:refs/tessera/*'
 for c in a b; do git clone -q $D/$x.git $D/$x-$c 2>/dev/null; done
done
ls $D
for x in n o; do cd $D/$x-a; python3 -c "
p='.tessera/registries.toml';s=open(p).read();assert '[policy]\ndraft = \"all\"\n' in s;open(p,'w').write(s.replace('[policy]\ndraft = \"all\"\n',''))"; git commit -qnam nopolicy; git push -q origin main; git -C $D/$x-b pull -q; done
cd /dev/shm/p5-judge2; exec /opt/numbers/venv/bin/python cost.py $1 > cost1.log 2>&1
