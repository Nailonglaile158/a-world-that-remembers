"""Anonymous Stage 1. Input stdin only. No project dependencies."""
import hashlib,sys,json
from collections import Counter
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sig(x):return hashlib.sha256(canon(x)).hexdigest()
def calc(doc):
    result=[]
    for task in doc['input']:
        a,b,p=task['left'],task['right'],task['port']
        x=doc['groups'][a][p]
        y=doc['groups'][b][p] if b else []
        assert sig([x,y])==task['vector'] and len(x)==task['n']
        def z(vec):
            return [[sum(k for k,s in r),sum(int(s=='KCAP') for k,s in r),sum(int(k>0) for k,s in r)] for r in vec]
        v=[[i-j for i,j in zip(s,t)] for s,t in zip(z(x),z(y) if b else [[0]*3]*len(x))]
        totals=list(map(sum,zip(*v)))
        result.append(dict(task,byEnv=v,totals=totals,den=4*len(v),
                stops=[dict(Counter(w for r in val for k,w in r)) for val in (x,y)],
                sign=(totals[0]>0)-(totals[0]<0),decision=None))
    return result
if __name__=='__main__':
    sys.stdout.buffer.write(canon(calc(json.load(sys.stdin))))
