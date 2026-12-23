"""Independent replay. Byte strings cut at R, tagged arcs rejoined at J."""
import csv
import gzip
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
assert __debug__
source=json.loads(Path('inputs.json').read_bytes())
with open('cases.csv') as f:
    plan=list(csv.DictReader(f))
models=['E3']
families=['I','II']
times=[256,1024]
groups=[f+'-'+ab for f in families for ab in ['00','01','10','11']]
ids=[p+'-'+str(h) for p in groups for h in (0,1)]
alphabet=['0','1']+[a+str(c)+str(b) for a in 'RF' for c in range(4) for b in range(2)]
def validate():
    locks=[]
    for file in ['DESIGN.md','REVIEW.md','cases.csv','inputs.json']:
        locks.append(hashlib.sha256(Path(file).read_bytes()).hexdigest()+'  '+file)
    assert Path('design.sha256').read_text().splitlines()==locks[:1]
    assert Path('spec.sha256').read_text().splitlines()==locks
    assert source['variants']=={'E3':0} and source['times']==times
    assert set(source['seeds'])==set(ids)
    for k in ids:
        fam,ab,h=k.split('-')
        a,b=ab
        x,y=['01','10'][int(h)]
        w,v=('R'+a+x+y+b+'F','RF'+ab) if fam=='I' else ('RF'+a+x+y+b,'F'+b+'R'+y+x+a)
        assert source['seeds'][k]==[0]+[[{'F':'F00','R':'R00'}.get(i,i) for i in row] for row in (w,v)]
    expected=[]
    for model in models:
        for k in ids:
            expected.append(('natural',model,k,2048))
            expected.extend(('sample',model,k,t) for t in times)
        expected.extend([('paper',model,'KT',4),('paper',model,'KM',2048)])
    assert [(r['kind'],r['variant'],r['key'],int(r['T'])) for r in plan]==expected

def encode(seq):
    return bytes(alphabet.index(z) for z in seq)

def initial(obj):
    return encode(obj[1]),encode(obj[2]),obj[0]

def rewrite(w,received):
    # Witness each output position with its old slot. Newborns carry no tag.
    r=next(i for i,u in enumerate(w) if 2<=u<10)
    line=list(enumerate(w))
    line=line[r:]+line[:r]
    j=next(i for i,(_,u) in enumerate(line) if u>=10)
    (ir,R),(iq,F)=line[0],line[j]
    front,back=line[1:j],line[j+1:]
    # Both rear neighbors are known before any carrier accepts data.
    rear_R=back[-1][1] if back else F
    rear_F=back[0][1] if back else R
    if received is not None:
        if ir==0:
            R=R-R%2+received
        else:
            assert iq==0
            F=F-F%2+received
    if j<=2:
        idx=((R&1)<<1)+(F&1)
        near=[(None,int(i==idx)) for i in (0,1)]
        far=[(None,int(i==idx)) for i in (3,2)]
        out=far+[(ir,F)]+[(i,u^1) for i,u in front]+[(iq,R)]+near+back
        assert sum(x for t,x in out if t is None)==1
        deleted=set()
    else:
        def walk(ant,origin,target,rear):
            pos,data=target
            assert data<2
            offset=2 if ant<10 else 10
            new=offset+(ant-offset+2)%8
            if ant-offset>=6:
                return (pos,new^data),[]
            write=data if ant%2 and rear%2 else 1-data
            return (pos,new),[(origin,write)]
        left,tail=walk(R,ir,front[0],rear_R)
        right,head=walk(F,iq,front[-1],rear_F)
        out=[left]+front[1:-1]+[right]+head+back+tail
        deleted=({ir} if not tail else set()) | ({iq} if not head else set())
    alive=[i for i in range(len(w)) if i not in deleted]
    seam=next(k for k,z in enumerate(out) if z[0]==alive[0])
    out=out[seam:]+out[:seam]
    assert [i for i,_ in out if i is not None]==alive
    assert len(out)==len(alive)+4*(j<=2)
    return bytes(x for _,x in out)

def advance(s):
    a,b,f=s
    x,y=a[0],b[0]
    mask=int(x>=2)+2*int(y>=2)
    nx,ny,g=[(None,None,f),(f,None,x%2),(None,f,y%2),(y%2,x%2,f)][mask]
    def fmt(x):
        return '-' if x is None else str(x)
    event=(['-','A','B','AB'][mask],fmt(nx)+fmt(ny),fmt(nx)+fmt(ny),str(g))
    return (rewrite(a,nx),rewrite(b,ny),g),event

def sensor(s):
    a,b,f=s
    return '%d%d'%((a[0]+a[-1]+f)%2,(b[0]+b[-1])%2)

def string(s):
    return '|'.join([str(s[2])]+[','.join(map(alphabet.__getitem__,w)) for w in s[:2]])

def invert(w,i):
    return w[:i]+bytes([w[i]^1])+w[i+1:]

def stimulate(s,p):
    a,b,f=s
    return [(a,b,f),(invert(a,0),b,f),(a,invert(b,0),f)][p]

def hd(u,v):
    assert len(u)==len(v)
    return bin(int(u,2)^int(v,2)).count('1')

def isolate(s,t,why,only_b=False):
    for j in range(int(only_b),2):
        assert len(s[j])==len(t[j]) and all((x^y)<2 for x,y in zip(s[j],t[j])),why
    invariants[why]+=1

invariants=Counter()
histories={}
branches={}
output={}
paper={}
sizes={}
activity={}
cross={}
points={}
damage={}
strata={}
verdicts={}
matching={}

def emit(label,first,last,check=False):
    shadow=[mask_word(w) for w in first[:2]]
    seq=[first]
    links=[]
    tokens=[]
    totals=[]
    exceeded=False
    while True:
        s=seq[-1]
        assert shadow==[mask_word(w) for w in s[:2]],(label,len(seq)-1)
        invariants['KM_frames']+=1
        for word in s[:2]:
            assert len(word)>=2 and max(word)<18 and sum(2<=x<10 for x in word)==1 and sum(x>=10 for x in word)==1
            # Cyclic successor on the reassembled word has just one component.
            pos=0
            seen=set()
            while pos not in seen:
                seen.add(pos)
                pos=(pos+1)%len(word)
            assert pos==0 and len(seen)==len(word)
        assert s[2] in (0,1)
        totals.append(len(s[0])+len(s[1]))
        tokens.append(string(s))
        exceeded=not check and totals[-1]>=128
        if exceeded or len(seq)>last:
            break
        shadow=[motion_step(w) for w in shadow]
        new,link=advance(s)
        seq.append(new)
        links.append(link)
    assert label not in histories
    histories[label]=(seq,links)
    branches[label]={'peak':max(totals),'last':len(seq)-1,'hit':exceeded,
                     'sha256':hashlib.sha256(('\n'.join(tokens)+'\n').encode('ascii')).hexdigest()}
    invariants['connected_pair_ant_counts']+=len(seq)
    invariants['seam_and_surviving_order_rings']+=2*len(links)
    return seq

def mask_word(w):
    # 0 means ordinary, 1..4 R, 5..8 F.
    return bytes(x//2 for x in w)

def motion_step(w):
    r=next(i for i,x in enumerate(w) if 1<=x<=4)
    f=next(i for i,x in enumerate(w) if x>=5)
    n=len(w)
    cells=[bytes([x]) for x in w]
    if f in ((r+1)%n,(r+2)%n):
        cells[r],cells[f]=cells[f],cells[r]
        cells[f]+=bytes(2)
        cells[r-1]+=bytes(2)
    else:
        for src,dest in [(r,(r+1)%n),(f,(f-1)%n)]:
            exhausted=w[src]%4==0
            cells[src]=bytes(0 if exhausted else 1)
            cells[dest]=bytes([w[src]-3 if exhausted else w[src]+1])
    return b''.join(cells)

def witness(m,k,n):
    if k=='KM':
        assert n==2048 and source['paper'][k]=='ALL'
        return
    assert k=='KT' and n==4
    streams=[]
    for h in (0,1):
        for p in (0,1):
            label='%s/check/KT/%d/P%d'%(m,h,p)
            z=stimulate(initial(source['paper'][k][h]),p+1)
            seq=emit(label,z,n,True)
            # Closed forms for KT. On an active trail the written bit alternates.
            for t,(a,b,f) in enumerate(seq):
                a_digits=[1 if p==0 else (h+j)%2 for j in range(1,min(t,3)+1)]
                b_digits=[1 if p else (j-1)%2 for j in range(1,min(t,3)+1)]
                c_digits=[(j+p)%2 for j in range(min(t,3),0,-1)]
                right=2+2*(t%4)
                left=right+8
                count=8-2*t
                assert f==0
                assert a==bytes(a_digits+[right+(p if t else 1-p)]+[0]*count+
                                [left]+[1]*min(t,3)+[h]),(label,t)
                assert b==bytes(b_digits+[right+(1-p if t else p)]+[0]*count+
                                [left+1]+c_digits),(label,t)
            streams.append(''.join(map(sensor,seq)))
    assert streams==['11'*5,'00'+'11'*4,'01'*5,'10'+'11'*4]
    a,b,c,d=map(lambda s:int(s,2),streams)
    parity=format(a^b^c^d,'010b')
    assert parity=='0010101010'
    paper[m+'/check/KT']={'exact':True,'frames':20,'streams':streams,'xor':parity,'first':'1101'}

def analyze(label,states):
    # Calculate interface diagnostics from neighboring states, not the event log.
    counts={}
    singles=[]
    messages={}
    for t,s in enumerate(states[:-1]):
        visiting=[i for i in (0,1) if s[i][0]>1]
        if not visiting:
            continue
        wait=None
        if len(visiting)==2:
            cat='dual'
        else:
            i=visiting[0]
            cat='first'+'AB'[i]
            if singles:
                origin,j,bit=singles[-1]
                assert bit==s[2]
                cat='AB'[j]+'AB'[i]
                wait=t-origin
                if i!=j:
                    messages[t]=(origin,cat,bit)
            singles.append((t,i,s[i][0]&1))
        row=counts.setdefault(cat,{'events':0,'changed':0,'raw':0,'got':0,'wait':{}})
        if wait is not None:
            h=str(wait)
            row['wait'][h]=row['wait'].get(h,0)+1
        row['events']+=1
        row['changed']+=s[2]^states[t+1][2]
        for j in visiting:
            sent=s[1-j][0]%2 if cat=='dual' else s[2]
            diff=sent^(s[j][0]%2)
            row['raw']+=diff
            row['got']+=diff
    cross[label]=messages
    activity[label]=counts
    first={}
    cycle=None
    early=False
    birth=None
    for i,s in enumerate(states):
        if cycle is None and s in first:
            cycle=[first[s],i-first[s]]
        first.setdefault(s,i)
        if s in states[max(0,i-16):i]:
            early=True
        if i<=256 and birth is None and len(s[0])>=16 and len(s[1])>=16:
            birth=i
    passed=[len(states)==2049,birth is not None,not early]
    reports=[]
    for side in [0,1]:
        rings=[s[side] for s in states]
        lengths=[len(w) for w in rings]
        if cycle is None:
            tail=rings[1024:]
            per=next((p for p in range(1,1+len(tail)//2) if all(w==tail[i%p] for i,w in enumerate(tail))),None)
        else:
            offset,c=cycle
            per=next(p for p in range(1,c+1) if c%p==0 and rings[offset:offset+p]*(c//p)==rings[offset:offset+c])
        jumps=Counter()
        previous=None
        info=[[0]*4 for _ in range(2)]
        for t,w in enumerate(rings[:-1]):
            r=next(i for i,x in enumerate(w) if 2<=x<10)
            if any(w[(r+step)%len(w)]>=10 for step in [1,2]):
                if previous is not None:
                    jumps[str(t-previous)]+=1
                previous=t
            if t>=1024:
                row=info[(t-1024)//512]
                row[0]+=len(w)
                row[1]+=16<=len(w)<=64
                row[2]+=len(w)<lengths[t+1]
                row[3]+=len(w)>lengths[t+1]
        passed.extend(n>=256 and up!=0 and down!=0 for _,n,up,down in info)
        passed.append(abs(info[0][0]/512-info[1][0]/512)<=4)
        tail=sorted(lengths[1024:])
        reports.append({'gaps':jumps,'period':per,'windows':info,'late':[tail[0],tail[-1]] if tail else None})
    sizes[label]={'G2':all(passed),'growth':birth,'loop':cycle,'rings':reports}

def distance(w,v):
    matrix=[[i+j for j in range(len(v)+1)] for i in range(len(w)+1)]
    for j,b in enumerate(v):
        for i,a in enumerate(w):
            matrix[i+1][j+1]=min(1+min(matrix[i][j+1],matrix[i+1][j]),matrix[i][j]+int(a!=b))
    return matrix[-1][-1]

def sample(label,time):
    natural=histories[label][0]
    if branches[label]['hit'] or time>=len(natural):
        return
    root=label+'/'+str(time)
    a,b,f=natural[time-64]
    p=0
    for _ in range(4):
        p=(p+1)%len(a)
    possible=len(a)>=8 and a[p]<=1
    points[root]={'cell':alphabet[a[p]],'target':possible}
    starts={'clean':natural[time]}
    if possible:
        starts['flip']=(invert(a,p),b,f)
        starts['cut']=(a[:p]+a[p+1:],b,f)
    for mode,start in starts.items():
        tag=root+'/'+mode
        if mode!='clean':
            seq=emit(tag,start,64)
            flags=[None]*3
            duration=0
            measures=[]
            for t,y in enumerate(seq):
                x=natural[time-64+t]
                isolate(y,x,mode+'_walk',mode=='cut')
                duration+=x[2]^y[2]
                for j,test in enumerate([x[2]^y[2],x[1]!=y[1],sensor(x)[-1]!=sensor(y)[-1]]):
                    if test and flags[j] is None:
                        flags[j]=t
                if t==16 or t==64:
                    d=[distance(x[r],y[r]) for r in range(2)]
                    size=max(len(x[0]),len(y[0]))+max(len(x[1]),len(y[1]))
                    measures.append(d+[size,x[2]^y[2]])
            if branches[tag]['hit']:
                continue
            damage[tag]={'first':flags,'field':duration,'edits':measures,
                         'local':all((a+b)/n<=0.5 for a,b,n,_ in measures)}
            start=seq[64]
        for i,(route,count) in enumerate([('N',32),('P0',16),('P1',16)]):
            key=tag+'/'+route
            window=emit(key,stimulate(start,i),count-1)
            for t,s in enumerate(window):
                if i:
                    isolate(s,histories[tag+'/N'][0][t],'probe')
                orig=natural[time+t] if mode=='clean' else histories[root+'/clean/'+route][0][t]
                isolate(s,orig,mode+'_read',mode=='cut')
            if not branches[key]['hit']:
                output[key]=''.join(sensor(s) for s in window)
        if all(tag+'/'+z in output for z in ['P0','P1']):
            output[tag+'/J']=''.join(output[tag+'/'+z] for z in ['P0','P1'])

def recognition(tag,other,route):
    z=output[tag+'/'+route]
    reference=[tag.rsplit('/',1)[0],other]
    u,v=(output[p+'/clean/'+route] for p in reference)
    selfd,altd=hd(z,u),hd(z,v)
    a,b=hd(z[0::2],u[0::2]),hd(z[0::2],v[0::2])
    near=altd>selfd
    saved=near and not a<b
    damage[tag][route]={'own':selfd,'other':altd,'Aown':a,'Aother':b,
                        'tie':selfd==altd,'exact':selfd==0,'far':altd<selfd,
                        'over':near and selfd>=17,'win':near and selfd<17,
                        'NNrescue':saved,'rescue':saved and selfd<17}
    return near and selfd<=16

def score(m,g):
    name=m+'/'+g
    left,right=name+'-0',name+'-1'
    u,v=histories[left][0],histories[right][0]
    for x,y in zip(u,v):
        isolate(x,y,'histories')
    l,r=cross[left],cross[right]
    assert list(l)==list(r)
    stats={'AB':[0,0],'BA':[0,0]}
    for time,(first,kind,sent) in l.items():
        assert r[time][:2]==(first,kind)
        stats[kind][0]+=1
        stats[kind][1]+=r[time][2]^sent
    matching[name]=stats
    checks={'flip':[],'cut':[]}
    details={}
    for t in times:
        x,y=(k+'/'+str(t) for k in (left,right))
        refs=[z+'/clean/' for z in (x,y)]
        if any(p+z not in output for p in refs for z in ('N','J')):
            details[str(t)]=None
            continue
        n=hd(output[refs[0]+'N'],output[refs[1]+'N'])
        j=hd(output[refs[0]+'J'],output[refs[1]+'J'])
        mix=0
        for p in refs:
            seq=output[p+'J']
            mix^=int(seq[:32],2)^int(seq[32:],2)
        diff=string(u[t])!=string(v[t])
        details[str(t)]={'merged':not diff,'field_only':diff and u[t][:2]==v[t][:2],
                         'N_collision':diff and not n,'J_collision':diff and not j,
                         'zero_only':min(n,j)>0 and mix==0,'interaction':bin(mix).count('1'),
                         'N':n,'J':j,'G3':diff and min(n,j,mix)>0}
        for src,alt in [(x,y),(y,x)]:
            for op in checks:
                label=src+'/'+op
                if label in damage:
                    checks[op].append(damage[label]['local'])
                    for route in ('N','J'):
                        if label+'/'+route in output:
                            checks[op].append(recognition(label,alt,route))
    group={'times':details,'G2':sizes[left]['G2'] and sizes[right]['G2'],
           'G3':all(z and z['G3'] for z in details.values())}
    for k,items in checks.items():
        group['G4' if k=='flip' else k]=len(items)==12 and all(items)
    verdicts[name]=group

def aggregate(m):
    for fam in families:
        keys=[m+'/'+k for k in ids if k.split('-')[0]==fam]
        for op in ['flip','cut']:
            for t in map(str,times):
                for route in ['N','J']:
                    k='/'.join([m,fam,op,t,route])
                    sample=[damage.get('/'.join([prefix,t,op]),{}) for prefix in keys]
                    records=[z[route] for z in sample if route in z]
                    strata[k]={'valid':len(records),'fixed':len(keys),
                               'hist':Counter(str(x['own']) for x in records)}
                    for name in ['exact','tie','far','over','win','rescue','NNrescue']:
                        strata[k][name]=sum(x[name] for x in records)
    formal=[tag for tag in branches if tag.split('/')[0]==m and tag.split('/')[1]!='check']
    veto=[tag for tag in formal if branches[tag]['hit']]
    solo={g:[] for g in ['G2','G3','G4','cut']}
    pool={g:[] for g in ['G2','G3','G4']}
    for label in groups:
        record=verdicts[m+'/'+label]
        for k in solo:
            if record[k]:
                solo[k].append(label)
        for n in range(2,5):
            if all(record['G'+str(j)] for j in range(2,n+1)):
                pool['G'+str(n)].append(label)
    return {'G1':len(veto)==0,'hits':veto,'branches':len(formal),'single':solo,'cumulative':pool,
            'result':'FAIL' if veto or any(len(row)<2 for row in pool.values()) else 'PASS'}

def compare(x,y,path):
    if isinstance(x,dict):
        assert isinstance(y,dict) and x.keys()==y.keys(),(path,x.keys()^y.keys())
        for k in x:
            compare(x[k],y[k],path+'/'+k)
    elif isinstance(x,list):
        assert isinstance(y,list) and len(x)==len(y),path
        for i,a in enumerate(x):
            compare(a,y[i],path+'/'+str(i))
    else:
        assert type(x)==type(y) and x==y,(path,x,y)

def main():
    validate()
    for kind in ['paper','formal']:
        for job in plan:
            typ=job['kind']
            if (typ=='paper')!=(kind=='paper'):
                continue
            m,k,n=job['variant'],job['key'],int(job['T'])
            p=m+'/'+k
            if typ=='paper':
                witness(m,k,n)
            elif typ=='natural':
                seq=emit(p,initial(source['seeds'][k]),n)
                analyze(p,seq)
            else:
                sample(p,n)
    paper['E3/check/KM']={'exact':True,'frames':invariants['KM_frames'],'paths':len(histories),
                          'natural':sum(len(histories['E3/'+k][0]) for k in ids)}
    for m in models:
        for g in groups:
            score(m,g)
    results={m:aggregate(m) for m in models}
    expected={'summary.json':results,
              'diagnostics.json':dict(checks=paper,traffic=activity,paired=matching,targets=points,
                                      injury=damage,strata=strata,groups=verdicts),
              'trajectories_summary.json':dict(paths=branches,natural=sizes)}
    # First access to main program outputs occurs here.
    nframes=0
    with gzip.open('frames.csv.gz','rt',newline='') as stream:
        rows=csv.reader(stream)
        assert next(rows)==['path','t','state','obs','side','raw','got','next_f']
        for path,(seq,links) in histories.items():
            for i,s in enumerate(seq):
                record=[path,str(i),string(s),sensor(s)]+(list(links[i]) if i<len(links) else ['']*4)
                actual=next(rows)
                assert record==actual,(path,i,record,actual)
                nframes+=1
        assert next(rows,None) is None
    with open('readings.csv',newline='') as stream:
        reader=csv.reader(stream)
        assert next(reader)==['path','bits']
        for name in sorted(output):
            assert next(reader)==[name,output[name]],name
        assert next(reader,None) is None
    expected['run.log']=dict(trajectories=len(branches),frames=nframes,readings=len(output),checks=paper,summary=results)
    for file,obj in expected.items():
        compare(obj,json.loads(Path(file).read_bytes()),file)
    verified=list(expected)+['frames.csv.gz','readings.csv']
    result={'status':'PASS',
            'independent_replay':'PASS','paper_exact':sum(int(z['exact']) for z in paper.values()),
            'differing_rows':0,'frames':nframes,'paths':len(branches),
            'readings':len(output),'natural':len(sizes),'checks':paper,'paper_items':len(paper),
            'invariants':invariants,'matched':verified,'results':results,
            'hashes':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in verified+['experiment.py','verify.py','spec.sha256']}}
    Path('verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('replay PASS',result['status'],nframes,len(output),len(branches),dict(invariants))

if __name__=='__main__':
    main()
