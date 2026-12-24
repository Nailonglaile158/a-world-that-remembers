from protocol import *
import subprocess,traceback
def exceptions():
    check_list('stage1/raw.sha256')
    assert jread('structure.json')['pass'] and jread('witness.json')['pass']
    js=list(packets())
    assert jread('host_signatures.json')==json.loads(canon([[j.key,j.sig,j.group,[[q.final,q.shared,[sha(s.raw) for s in q.scores]] for q in j.boards]] for j in js]))
    emit(P/'exceptions.json',[[j.key,u,p,s.e,s.a,s.f,s.K,s.why,s.n,sha(s.raw)]
        for j in js for u,q in enumerate(j.boards) for p,s in enumerate(q.scores) if s.why!='KCAP'])
    lock(P/'exceptions.sha256',list(P.iterdir()))
def run():
    assert not (P/'opened.json').exists()
    started=time.time()
    exceptions()
    subprocess.run([sys.executable,'-B','src/custodian.py','anon'],check=True)
    with (P/'anonymous.json').open('rb') as f,(P/'blind.json').open('xb') as out:
        subprocess.run([sys.executable,'-I','-B','src/blind.py'],stdin=f,stdout=out,check=True)
    try: result=review()
    except Exception:
        (P/'first_difference.txt').write_text(traceback.format_exc());raise
    emit(P/'id_audit.json',result)
    emit(P/'blind_time.json',dict(seconds=time.time()-started,at=time.time()))
    lock(P/'blind.sha256',list(P.iterdir()))
    print('bidirectional recomputation and blind seal OK')
if __name__=='__main__':run()
