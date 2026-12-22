"""Freeze the timing and absolute probe paths. No recentering or per-case search."""
from gate import initial,output,path,INPUTS,LEFT,RIGHT,Q,S,QS,endpoints
from survey import starts,save

def check(bg):
    truth=''
    phases=True
    for x,y in INPUTS:
        h=path(initial(bg,x,y)|{Q})
        truth+=output(h[-1])
        phases &= (endpoints(h[32],QS)=='11' and endpoints(h[56],QS)==str(1-x)+'1'
                   and endpoints(h[104],QS)==str(1-x)+str(1-x*y))
    return dict(truth_00_01_10_11=truth,nand=int(truth=='1110'),states_and_nand=int(phases and truth=='1110'))

if __name__=='__main__':
    print('empty control',check(set()),'isolated',check(LEFT|RIGHT),flush=True)
    items=[dict(idx=i,**check(bg)) for i,bg in starts(8,11000) if i>10000]
    print('held out',len(items),sum(r['nand'] for r in items),sum(r['states_and_nand'] for r in items))
    save('heldout.csv',items)
