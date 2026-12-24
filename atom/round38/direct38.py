"""Run fixed main and paired batches, retaining trajectory-level records."""
from freeze38 import check,ROOT
from engine38 import run,CASES,PLANS,validate
from multiprocessing import get_context
import csv,os,time,json
from itertools import product
P=(15000,25000,30000,35000)
def jobs(pair):
    for family,ns in CASES.items():
        for n,plan,ppm,rep in product(ns,PLANS,P,range(64 if pair else 128)):
            if pair and n<195:continue
            seed=(680000000 if pair else 380000000)+100000*(195 if pair else n)+10000*PLANS.index(plan)+1000*P.index(ppm)+rep
            yield family,n,plan,ppm,rep,seed,pair
def job(x):
    family,n,plan,ppm,rep,seed,pair=x
    result=[]
    for f in (0,1):
        r=run((family,n,plan,f,ppm,rep,seed))
        del r['seconds']
        result.append(r)
    return result,pair
def write(name,rows):
    with (ROOT/name).open('w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        for row in rows:
            w.writerow({k:(v if type(v) in (int,str) else json.dumps(v,separators=(',',':'))) for k,v in row.items()})
def main():
    check()
    print('validate',validate(),flush=True)
    tasks=list(jobs(False))+list(jobs(True))
    tasks.sort(key=lambda x:(not(x[1] in (190,196) and x[3]==25000 and not x[-1]),x[0]!='NN',-x[3],x[4]))
    now=time.perf_counter()
    batches=[[],[]]
    with get_context('spawn').Pool(int(os.getenv('R38_WORKERS','8'))) as pool:
        for j,(r,pair) in enumerate(pool.imap_unordered(job,tasks),1):
            batches[pair].extend(r)
            if j%256==0 or j==len(tasks):
                print(j*2,len(tasks)*2,round(time.perf_counter()-now,2),flush=True)
            if j>=512 and not getattr(main,'saved',False):
                sub=[r for r in batches[0] if r['n'] in (190,196) and r['ppm']==25000 and r['wire']==0]
                if len(sub)==512:
                    write('calibration_naive.csv',sorted(sub,key=lambda v:(v['n'],v['plan'],v['rep'])))
                    main.saved=True
    for r,name,total in zip(batches,['direct.csv','pair_110_111.csv'],[24576,2048]):
        assert len(r)==total
        write(name,sorted(r,key=lambda v:tuple(v[k] for k in ('n','plan','ppm','rep','wire'))))
if __name__=='__main__':main()
