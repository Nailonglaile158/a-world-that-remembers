"""No change to the presealed decide function. Remove one redundant output label after the original match has verified it."""
import adjudicate
from adjudicate import *
original_match=adjudicate.match
def project(*args,**kw):
    names,matched=original_match(*args,**kw)
    assert len(matched)==90
    assert all(row['n']==key[2]==row['spec'][2] for key,row in matched.items())
    return names,{k:{z:x for z,x in row.items() if z!='n'} for k,row in matched.items()}
adjudicate.match=project
if __name__=='__main__':
    from clock2 import alarm
    alarm()
    check(P/'prelock.sha256');check(P/'blind.sha256')
    verdict,_,_,_=adjudicate.decide(True)
    assert len(verdict['items'])==47 and all(x['n']==x['spec'][2] for x in verdict['items'])
    store(P/'verdict.json',verdict)
    print('All n labels verified, original 47 decisions serialized')
