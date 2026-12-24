"""Only R50 archive keys, hard locked in both launcher and compiled harness."""
from build import *
import json,base64,zlib,time,statistics,platform,datetime,gzip,math
G=Path('gate1')
def compile_r(folder):
    # Preserve KERNEL and original report, run, observer and plan bodies.
    node=next(n for n in tree.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='C')
    body=ast.literal_eval(node.value.right)
    body=body[:body.index('int main(')]
    def sub(s,t):
        nonlocal body
        assert body.count(s)==1,s
        body=body.replace(s,t)
    sub('static void sample_port(', (src/'reader_d.inc').read_text()+'\nstatic void sample_port(')
    sub('if(!emit(board[u]+start[j]','if(!dual_emit(board[u]+start[j]')
    sub('for(int v=0;v<ns/4;v++)look(u,v,j,0);',r'''
 clock_t t=0;
 if(profile)t=clock();
 calls++;
 look(u,0,j,0);
 if(ns==6)sample_port(u,0,j,0,2);
 if(profile)observer_ticks+=clock()-t;''')
    sub('while(left&&A<cap){','double wall=now();clock_t cpu=clock();\n while(left&&A<cap){')
    sub('if(trace){','if(0){')
    sub('for(int u=begin;u<end;u++){\n   for(int j=0;j<ns;j++)if(!scores',r'''
 double used=(clock()-cpu)/(double)CLOCKS_PER_SEC,dtwall=now()-wall;
 fprintf(stderr,"%d %.9f %.9f %.9f %lld %lld\n", A+F-3*bursts,dtwall,used,
 observer_ticks/(double)CLOCKS_PER_SEC,calls,dreads);
 for(int u=begin;u<end;u++){
   for(int j=0;j<ns;j++)if(!scores''')
    main=r'''
int main(int argc,char **argv){
 assert(argc==8);
 B=atoi(argv[1]);model=atoi(argv[2]);int r=atoi(argv[3]),ports=atoi(argv[4]),prefix=atoi(argv[5]);
 profile=atoi(argv[6]);independent=atoi(argv[7]);
 assert((B==6||B==10||B==14||B==18)&&(r==0||r==1));
 assert(ports==4||ports==6);
 assert(model==5||model==2||model==3||model==4);
 U seed=(model==4?761000000000ULL:760000000000ULL)+B*1000+r*10;
 init();setup();ns=ports;
 for(int w=0;w<4096;w++){
    int j=decode_r(w,0);ball[w]=j<0?255:j;
 }
 run(seed,-1,prefix);
 return 0;
}
'''
    extra='''
#include <time.h>
static double now(void){
 struct timespec t;
 clock_gettime(CLOCK_MONOTONIC,&t);
 return t.tv_sec+t.tv_nsec*1e-9;
}
'''
    code=kernel+b'\n'+(src/'r_append.inc').read_bytes()+extra.encode()+body.encode()+main.encode()
    assert code[:3797]==kernel
    path=Path(folder)/'replay'
    subprocess.run(['cc',*flags,'-include','time.h','-x','c','-','-o',str(path)],input=code,check=True)
    return path,sha(code)
def main():
    assert json.loads((G/'G3.json').read_text())['verdict']=='PASS'
    assert json.loads((G/'G4_release.json').read_text())['closed']>=8258
    for name in ['G0','G1','G2','cones','seeds','G3_cross','G4_pairs']:
        assert (G/(name+'.json')).is_file()
    start=time.monotonic()
    raw=(history/'r50_v3_results.json').read_bytes()
    assert sha(raw)=='913e786a5f553e926928317ff1feb34c0f83b15ee168ea0f3f2eb5edbfd1b723'
    arc=json.loads(raw)
    assert arc['kernel']==sha(kernel) and arc['source']==sha(r)
    groups=[x for x in arc['groups'] if x['group'] in ('S','X','B','N') and x['r']<2]
    assert len(groups)==32
    prefix_counts={};measurements=[];evidence=[]
    def binary(s):return zlib.decompress(base64.b64decode(s))
    def compare(rows,g,full=None):
        for u,row in enumerate(rows):
            assert row['input']==g['rows'][u]['input']
            for j,s in enumerate(row['runs']):
                if j>=4:
                    if full and s['why']!='prefix':assert s==full[u]['runs'][j]
                    continue
                f=g['rows'][u]['runs'][j]
                for key in ('act','flips','bursts','K','clock','why','events'):
                    assert s[key]==f[key],(g['group'],g['B'],g['r'],u,j,key)
                assert binary(f['raw'])==bytes.fromhex(s['raw'])
                assert s['act']/(14*g['B']**2)==f['T']
                if full:assert s==full[u]['runs'][j]
    with tempfile.TemporaryDirectory(dir=G) as td,gzip.open(G/'R32.jsonl.gz','wt') as out:
        exe,digest=compile_r(td)
        def one(g,n,prefix=0,profile=0,audit=0):
            b,m,k=g['B'],g['group'],g['r']
            assert g['seed']==(761000000000 if m=='X' else 760000000000)+b*1000+10*k
            params=[b,dict(S=5,X=4,B=2,N=3)[m],k,n,prefix,profile,audit]
            proc=subprocess.run([str(exe),*map(str,params)],capture_output=True,check=True)
            lines=proc.stdout.splitlines()
            assert len(lines)==5
            rows=[json.loads(x) for x in lines[:4]]
            bits=list(map(int,lines[4].split()))
            count,wall,cpu,obs,calls,checks=proc.stderr.split()
            if prefix:assert int(count)==prefix
            meta=dict(case=[m,b,k],ports=n,profile=profile,audit=audit,events=int(count),wall=float(wall),
                      cpu=float(cpu),observer=float(obs),calls=int(calls),d_reads=int(checks))
            return rows,bits,meta
        for index,g in enumerate(groups):
            prefix=max(v['act']+v['flips']-3*v['bursts'] for row in g['rows'] for v in row['runs'][:4])
            full,bits,meta=one(g,6,audit=1)
            compare(full,g)
            assert all(s['why'] not in ('prefix','H_safe') for row in full for s in row['runs'])
            out.write(json.dumps(dict(meta=meta,seed=g['seed'],rows=full,bits=bits),separators=(',',':'))+'\n')
            evidence.append(meta)
            for rep in range(3):
                previous=None
                for ports in ((4,6) if (index+rep)%2==0 else (6,4)):
                    rows,bitprefix,v=one(g,ports,prefix)
                    compare(rows,g,full)
                    if previous!=None:assert previous==bitprefix
                    previous=bitprefix
                    measurements.append(dict(v,rep=rep))
        for g in groups:
            prefix=max(v['act']+v['flips']-3*v['bursts'] for row in g['rows'] for v in row['runs'][:4])
            for n in [4,6]:
                rows,bits,m=one(g,n,prefix,profile=1)
                compare(rows,g)
                measurements.append(m)
    audit={}
    for n in (4,6):
        rows=[m for m in measurements if m['ports']==n and not m['profile']]
        instrument=[m for m in measurements if m['ports']==n and m['profile']]
        totals={k:sum(m[k] for m in rows)/3 for k in ['events','wall','cpu','calls','d_reads']}
        times=[sum(x['wall'] for x in rows if x['rep']==rep) for rep in range(3)]
        totals.update(rate10k=totals['events']/totals['wall']/1e4,cpu_pct=100*totals['cpu']/totals['wall'],
                      observer_cpu_pct_instrumented=100*sum(m['observer'] for m in instrument)/sum(m['cpu'] for m in instrument),
                      wall_repeats=times)
        audit[n]=totals
    assert audit[4]['events']==audit[6]['events']
    doc=dict(seconds=time.monotonic()-start,source_sha256=digest,regression=evidence,stats=audit,
             samples=measurements,zero_diff=True,full_d_checks=sum(m['d_reads'] for m in evidence))
    (G/'R32.json').write_text(json.dumps(doc,sort_keys=True)+'\n')
if __name__=='__main__':main()

