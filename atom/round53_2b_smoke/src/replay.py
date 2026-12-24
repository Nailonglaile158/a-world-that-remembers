from run import *
from build import flags
def run_replay(args):
    g,file,u,p,slow=args
    j=next(j for j in read((P/g/file).read_bytes()) if j.arm=='B3')
    s=j.boards[u].scores[4+p]
    cmd=['build/replay',*map(str,[j.seed,j.b,u,p,s.e,slow,int(j.c==8)])]
    expected=b''.join(struct.pack('<6i',*e[:4],e[11],e[13])+e[-1][:2*j.b] for e in s.events)+struct.pack('<3i',s.n,s.a,s.f)+s.raw
    actual=subprocess.check_output(cmd)
    assert actual==expected,(args,len(actual),len(expected))
    return dict(seed=j.seed,input=u,cond=j.cond,port=PORT[4+p],K=s.K,events=s.e,edges=s.n,terminal=sha(s.raw),diff=0)
if __name__=='__main__':
    subprocess.run(flags+['-DVERSION=3','src/replay.c','src/oracle.c','-o','build/replay'],check=True)
    cases=[('main','S_18_00.bin',0,0,0),('main','H3_18_01.bin',2,1,2),('main','W3_18_00.bin',3,0,1),('control','NegB_06_04.bin',0,1,0),('validation','NegB_06_98.bin',3,1,0)]
    with ThreadPoolExecutor(3) as ex:out=list(ex.map(run_replay,cases))
    (P/'replay.json').write_text(json.dumps(out,indent=2)+'\n')
    print('Replay OK',sum(x['events'] for x in out))
