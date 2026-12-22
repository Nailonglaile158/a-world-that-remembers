"""End-to-end closed-world validation. No truth-dependent particle packets."""
from itertools import product,combinations
from pilot import *
from route import TARGETS,block


FAULTS={'shatter':(-24,23),'silent':(23,-24)}


def zero_ports(m,H):
    T=H-128;x,y=m['center'];origin=(x+T-32,y+T-32)
    dt=H-T-1
    return ((origin[0]+1+dt,origin[1]-dt),(origin[0]-dt,origin[1]+1+dt))


def pattern(state,bx,by):
    return ''.join(str(int((bx+dx,by+dy) in state)) for dx,dy in ((0,0),(1,0),(0,1),(1,1)))


def main():
    mask_tests();cfg=config();H=cfg['H'];end=H+560
    fixed_start=fixed(cfg)
    forbidden={flight(p,-H) for p,v in TARGETS}
    assert not fixed_start&forbidden,'preencoded active input in fixed initial state'
    assert len(fixed_start)==66
    cases=[];results=[];frames=[];forks=[];costs=[]
    orbit=trace(S,4)
    def fault(j,kind):
        c=cfg['modules'][j]['center'];a,b=FAULTS[kind]
        return (c[0]+a,c[1]+b)

    def record(group,word,extras=(),cuts=(),detail='',target=None):
        initial=build(cfg,word)
        assert all(p not in initial for p in extras)
        assert all(p in initial for p in cuts)
        initial=(initial-set(cuts))|set(extras)
        assert not initial&forbidden
        ident='c%04d'%len(cases);h=trace(initial,end)
        code,value=decode_output(h,H);reads,cores,wires=observations(h,cfg)
        pairs=[]
        for j,m in enumerate(cfg['modules']):
            active=wires[2*j:2*j+2]
            zeros=''.join(str(int(p in h[H])) for p in zero_ports(m,H))
            pairs.append('1' if active=='11' and zeros=='00' else '0' if active=='00' and zeros=='11' else '?')
        endcores=[];held=[]
        for j,m in enumerate(cfg['modules']):
            cx,cy=m['center']
            local={(x-cx,y-cy) for x,y in h[-1] if abs(x-cx)<=7 and abs(y-cy)<=7}
            endcores.append('0' if not local else '1' if local==S else '?')
            held.append(str(int(all({(cx+x,cy+y) for x,y in orbit[t%4]}<=h[t] for t in range(64,end+1)))))
        cases.append(dict(id=ident,start=encode(initial),port=encode({PORT}),t0=H+548,t1=H+544,end=end))
        expected=str(int(word.count('1')>=2))
        results.append(dict(id=ident,group=group,word=word,detail=detail,extra=encode(extras),cut=encode(cuts),
                            n0=len(initial),code=code,actual=value,expected=expected,correct=int(value==expected),
                            reads64=reads,cores64=cores,activeH=wires,codedH=''.join(pairs),
                            endcores=''.join(endcores),held_after64=''.join(held),
                            target_occupied='' if target is None else int(target[1] in h[target[0]])))
        keep={0,30,31,32,33,34,64,H,H+104,H+180,H+181,H+328,H+436,H+437,
              H+460,H+461,H+492,H+494,H+528,H+544,H+548,end}
        for m in cfg['modules']:
            bx,by,t=m['split'];zt=H-128;cx,cy=m['center']
            for kind,x,y,a in (('one',bx,by,t),('zero',cx+zt-32,cy+zt-32,zt)):
                before=pattern(h[a],x,y);after=pattern(h[a+1],x,y)
                forks.append(dict(id=ident,channel=cfg['modules'].index(m),kind=kind,t=a,
                                  origin=encode({(x,y)}),before=before,after=after))
                keep.update((a,a+1))
                if group=='clean':
                    one=word[cfg['modules'].index(m)]=='1'
                    want=('1001','0110') if one==(kind=='one') else (
                         ('1000','0001') if kind=='one' else ('0001','1000'))
                    assert (before,after)==want,(ident,kind,before,after,want)
        for r in cfg['routes']:
            for turn in r['turns']:keep.update((turn['t']-1,turn['t'],turn['t']+1))
        for t in sorted(keep):frames.append(dict(id=ident,t=t,occupied=encode(h[t])))
        xs,ys=zip(*initial)
        costs.append(dict(id=ident,n0=len(initial),width=max(xs)-min(xs)+1,height=max(ys)-min(ys)+1,
                          area=(max(xs)-min(xs)+1)*(max(ys)-min(ys)+1),decision=H+548,end=end))
        if group in ('clean','single_fault'):
            assert value==expected,(group,detail,code)
        if group=='clean':
            assert reads==cores==word==''.join(pairs)
            assert wires==''.join(v*2 for v in word)
        print(ident,group,detail or word,code,reads,''.join(pairs),flush=True)

    for bits in product('01',repeat=3):record('clean',''.join(bits))
    for j in range(3):
        for kind in FAULTS:record('single_fault','111',[fault(j,kind)],detail='%s:%d'%(kind,j))
    for n in (1,2,3):
        for idxs in combinations(range(3),n):
            cuts=[tuple(cfg['modules'][j]['helper']) for j in idxs]
            record('no_split','111',cuts=cuts,detail='channels='+','.join(map(str,idxs)))
    # With no marks, remove the fork helpers too: no active inputs can be assumed preloaded.
    record('no_split_zero','000',cuts=[tuple(m['helper']) for m in cfg['modules']],detail='all_one_forks')
    for a,b in combinations(range(3),2):
        for ka,kb in (('shatter','shatter'),('silent','silent'),('shatter','silent')):
            record('double_fault','111',[fault(a,ka),fault(b,kb)],detail='%s:%d,%s:%d'%(ka,a,kb,b))
    for word in ('000','111'):
        record('merge_junk',word,[(-H-484,H+437)],detail='late_router_BL',target=(H+460,(-24,-23)))
        record('merge_junk',word,[(-H-8,-H-8)],detail='SE_center_line')
    for j,m in enumerate(cfg['modules']):
        bx,by,t=m['split'];p=(bx+1+t,by-t)
        record('split_junk','111',[p],detail='TR:%d'%j,target=(t,(bx+1,by)))
    m=cfg['modules'][0];bx,by,t=m['split']
    record('split_junk','101',[(bx+1+t,by-t)],detail='TR:0_on101',target=(t,(bx+1,by)))
    for word in ('000','111'):
        record('no_read_clock',word,cuts=[flight((-488,-544),-H)],detail='remove_Q')
    for j,m in enumerate(cfg['modules']):
        cx,cy=m['center']
        record('no_probe','111',cuts=[(cx-32,cy-32)],detail='channel=%d'%j)
    write('cases.csv',cases);write('results.csv',results);write('frames.csv',frames)
    write('forks.csv',forks);write('costs.csv',costs)
    clean={r['word']:r for r in results if r['group']=='clean'}
    influence=[]
    for word,r in clean.items():
        for j in range(3):
            if word[j]=='0':
                other=word[:j]+'1'+word[j+1:]
                rest=word[:j]+word[j+1:]
                changed=int(r['actual']!=clean[other]['actual'])
                assert changed==int(rest[0]!=rest[1])
                influence.append(dict(before_id=r['id'],after_id=clean[other]['id'],channel=j,changed=changed))
    write('influence.csv',influence)
    summary=[]
    for group in sorted({r['group'] for r in results}):
        rs=[r for r in results if r['group']==group]
        summary.append(dict(group=group,cases=len(rs),incorrect=sum(not r['correct'] for r in rs),
                            invalid=sum(r['actual']=='?' for r in rs),silent=sum(not r['correct'] and r['actual']!='?' for r in rs)))
    write('summary.csv',summary)
    print('COMPLETE',len(cases),'cases',len(cases)*end,'steps',len(frames),'snapshots',summary,flush=True)


if __name__=='__main__':main()
