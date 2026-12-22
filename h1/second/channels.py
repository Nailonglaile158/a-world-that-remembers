from survey import CORE, RULE, walk, window, coords, save
from itertools import product

def advance(s,n=16,p=0):
    return list(walk(s,RULE,n,p))[-1]

def free(s,n=16,p=0):
    return {(x+(1-2*((x-p)%2))*n,y+(1-2*((y-p)%2))*n) for x,y in s}

def ports():
    reads=[]
    erases=[]
    writes=[]
    for p in (0,1):
        for x,y in product(range(-16,11),repeat=2):
            pulse={(x,y)}
            if window(pulse) or window(free(pulse,16,p)):
                continue
            if not window(free(pulse,8,p)):
                continue
            out=advance(CORE|pulse,16,p)
            if window(out)==CORE and out-CORE!=free(pulse,16,p) and not p:
                reads.append((pulse, out-CORE, free(pulse)))
            if not window(out):
                if p:
                    writes.append((out,pulse))
                else:
                    erases.append((pulse,out))
    return writes,reads,erases

if __name__=="__main__":
    for a in ports(): print(len(a),*a[:10],sep='\n')
