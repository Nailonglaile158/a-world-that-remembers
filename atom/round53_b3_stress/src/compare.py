from verify import *
for a,b in [('data','replay'),('extension','extension_replay')]:
    n=0
    for x,y in itertools.zip_longest(audit(a),audit(b)):
        assert x.key==y.key
        for j in (x,y):
            for q in j.boards:
                for s in q.scores:s.wall=0
        assert x==y
        n+=1
    print(a,n,'identical after removing wall time')
a,b=root/'zero',root/'zero_replay'
for f in a.iterdir():
    if f.name=='timing.json':continue
    g=b/f.name
    if f.suffix=='.gz':assert gzip.open(f).read()==gzip.open(g).read()
    else:
        x,y=json.loads(f.read_text()),json.loads(g.read_text())
        if isinstance(x,dict):x.pop('seconds',None);y.pop('seconds',None)
        assert x==y,f
print('zero matched')
