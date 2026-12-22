"""Frozen gate-composition validation, missing packets and single-fault boundaries."""
import csv
from itertools import product
from gates import *


def reverse_free(p,t):
    s={p}
    for a in reversed(range(t)):
        s=advance(s,a)
    return next(iter(s))


def main():
    mask_tests()
    cases=[];results=[];frames=[];costs=[];probes=[]
    def record(group,word,s,detail='',target=None):
        ident='c%04d'%len(cases)
        h=trace(s,END);value,code=output(h)
        valid=[v for v in word if v!='?']
        target_value=next((v for v in '01' if valid.count(v)>=2),'?')
        cases.append(dict(id=ident,start=encode(s),port=encode({PORT}),t0=548,t1=544,end=END))
        at_target=''
        if target:
            t,p=target
            at_target=int(p in h[t])
        results.append(dict(id=ident,group=group,word=word,detail=detail,n0=len(s),code=code,
                            actual=value,expected=target_value,
                            correct='' if target_value=='?' else int(value==target_value),
                            target_occupied=at_target))
        keep=(0,104,180,181,328,436,437,438,460,461,462,492,494,528,544,548,560)
        for t in keep:
            frames.append(dict(id=ident,t=t,occupied=encode(h[t])))
        probes.append(dict(id=ident,center436=encode({p for p in h[436] if p in {(0,0),(0,1),(1,0),(1,1)}}),
                           minority437=int((0,0) in h[437]),
                           router460=encode({p for p in h[460] if -24<=p[0]<=-23 and -24<=p[1]<=-23}),
                           port544=int(PORT in h[544]),port548=int(PORT in h[548])))
        xs,ys=zip(*s)
        costs.append(dict(id=ident,points=len(s),width=max(xs)-min(xs)+1,height=max(ys)-min(ys)+1,
                          area=(max(xs)-min(xs)+1)*(max(ys)-min(ys)+1),end=END,
                          decision_time=548,auxiliary_points=36))
        return results[-1]

    # Includes eight binary rows, all 12 one-missing rows and all seven more-missing rows.
    primary={}
    for letters in product('01?',repeat=3):
        word=''.join(letters)
        group='binary' if '?' not in word else 'missing_one' if word.count('?')==1 else 'missing_more'
        r=record(group,word,initial(word))
        primary[word]=r
        if group=='binary' or (group=='missing_one' and r['expected']!='?'):
            assert r['correct']
    # All cube edges, not just a comparison with the expected arithmetic answer.
    edges=[]
    for word,r in primary.items():
        if '?' in word:continue
        for j in range(3):
            if word[j]!='0':continue
            other=word[:j]+'1'+word[j+1:]
            rest=word[:j]+word[j+1:]
            changed=int(r['actual']!=primary[other]['actual'])
            assert changed==int(rest[0]!=rest[1])
            edges.append(dict(input0=word,input1=other,channel=j,changed=changed,
                              before=r['actual'],after=primary[other]['actual']))
    write('influence.csv',edges)
    flips=[]
    for bit in '01':
        for j in range(3):
            word=bit*j+str(1-int(bit))+bit*(2-j)
            r=primary[word]
            assert r['actual']==bit
            flips.append(dict(original=bit*3,flipped_channel=j,word=word,id=r['id'],actual=r['actual'],correct=1))
    write('single_flip.csv',flips)
    for letters in product('01',repeat=3):
        word=''.join(letters);s=initial(word)
        record('no_read_clock',word,s-{(-488,-544)},'remove_Q')
        for j,packet in enumerate(packets(word)):
            for k,p in enumerate(sorted(packet)):
                record('partial_packet',word,s-{p},'channel=%d component=%d remove=%s'%(j,k,encode({p})))
    attacks={(x,y) for x in range(-8,9) for y in (-8,8)}
    attacks|={(x,y) for x in (-8,8) for y in range(-7,8)}
    targets={}
    for t,c in ((436,(0,0)),(460,(-24,-24))):
        for dx,dy in product((-1,0,1),repeat=2):
            p=(c[0]+dx,c[1]+dy)
            q=reverse_free(p,t)
            targets[q]=(t,p)
            attacks.add(q)
    for word in ('000','111'):
        s=initial(word)
        for p in sorted(attacks-s):
            record('voter_junk',word,s|{p},'add='+encode({p}),target=targets.get(p))
    write('cases.csv',cases);write('results.csv',results);write('frames.csv',frames)
    write('costs.csv',costs);write('probes.csv',probes)
    summary=[]
    for group in sorted({r['group'] for r in results}):
        rs=[r for r in results if r['group']==group]
        eligible=[r for r in rs if r['expected']!='?']
        summary.append(dict(group=group,cases=len(rs),specified=len(eligible),
                            invalid=sum(r['actual']=='?' for r in rs),
                            incorrect=sum(not r['correct'] for r in eligible),
                            silent=sum(r['actual']!='?' and not r['correct'] for r in eligible)))
    write('summary.csv',summary)
    print('VALIDATED',len(cases),'worlds,',len(cases)*END,'updates',flush=True)
    print(summary,flush=True)
    print('JUNK FAILURES',[(r['word'],r['detail'],r['code'],r['target_occupied']) for r in results
                           if r['group']=='voter_junk' and not r['correct']][:12],flush=True)


if __name__=='__main__':main()
