from g3 import *
def cycles():
    assert json.loads((G/"G3.json").read_text())["verdict"]=="PASS"
    t=time.monotonic();count=0;steps=0;lengths=collections.Counter()
    def close(key,begin,acts,pre):
        nonlocal steps,count
        seen={state():(begin,status()[26:32])}
        for k in range(1,33):
            err=play(acts,int(not key.startswith("IE/")));steps+=len(acts)-1
            if key.startswith('IE/'):validate(0,clean=False)
            if err:break
            st=state()
            if st in seen:
                first,prior=seen[st]
                n=status()[26:32]
                if min(n[i]-prior[i] for i in range(6))>=2:
                    count+=1;lengths[k+begin-first]+=1
                    return [key,first,k+begin,[n[i]-prior[i] for i in range(6)],sha(st)]
                break
            seen[st]=(k+begin,status()[26:32])
        store('G4_block.json',dict(case=key,step=k,code=err,board=board().hex(),edges=edges()))
        raise RuntimeError('unclosed or non-progressing loop: '+key)
    with gzip.open(G/'G4_cycles.jsonl.gz','wt') as out,gzip.open(G/'G3.jsonl.gz','rt') as records:
        for (key,c),line in zip(cases(),records):
            row=json.loads(line)
            b=c['B'];locked=initial(b,int(c['s'],2),c['holes'])
            seq=schedule(c,locked)
            assert sha(seq.tobytes())==row['prefix_sha'] and not play(seq,1)
            assert row['key']==key and board() and sha(board())==row['end_sha'] and row['edges']==edges()
            live=array.array('i',[i for i in range(14*b*b) if i not in locked]+[-1])
            result=close(key,16,live,row)
            out.write(json.dumps(result)+'\n')
        assert count==8258
        def extra(key,b,inp,holes,seq,lock=None,slot=None):
            locked=initial(b,inp,holes,lock,slot)
            assert not play(seq,1)
            live=array.array('i',[i for i in range(14*b*b) if i not in locked]+[-1])
            out.write(json.dumps(close(key,status()[3],live,None))+'\n')
        early=json.loads((G/'G2.json').read_text())['data']
        for hi,inp,rev,fill,y,*_ in early['A']:
            extra('A/'+str((hi,inp,rev,fill,y)),14,inp,range(hi,hi+6),
                  tape(14,rev,{y},(98,y) if fill else None)+tape(14,rev)*3)
        for b,k,h,m,rev,*_ in early['C']:
            skip={l*b*b+(b-1-y if m else y) for l in [0,10] for y in range(h)}
            extra('C/'+str((b,k,h,m,rev)),b,0,range(2*b-k,2*b) if m else range(b,b+k),
                  (tape(b,rev,skip)+tape(b,rev))*7)
        for val,rev,*_ in early['IE']:
            locked=initial(18,holes=[0,1,2],lock={3:val})
            assert not play(tape(18,rev)*6)
            live=array.array('i',[i for i in range(4536) if i not in locked]+[-1])
            out.write(json.dumps(close('IE/'+str((val,rev)),6,live,None))+'\n')
        for b,rev,x in itertools.product(widths,range(2),range(4)):
            for n in (0,b//2-1):
                extra('B/'+str((b,rev,x,n)),b,x,range(b*b-b,b*b-b+n),tape(b,rev)*4)
            for y in [0,1,b-2,b-1]:
                for kind in ('slot','lock'):
                    extra('stuck/'+str((b,rev,x,y,kind)),b,x,[],tape(b,rev)*5,**{kind:{y:L[x]}})
    assert count==8856
    store('G4_release.json',dict(seconds=time.monotonic()-t,closed=count,additional_steps=steps,cycles=lengths))
cycles()
