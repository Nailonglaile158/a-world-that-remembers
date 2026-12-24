"""Run only after complete signed ingest. No exceptions bypass a failed step."""
from clock2 import *
def main():
    alarm()
    check(P/'analysis.sha256')
    check(P/'raw.sha256')
    assert jread('manifest.json')['jobs']==3200
    env=dict(os.environ,TMPDIR=str(P/'tmp'),CLANG_MODULE_CACHE_PATH=str(P/'tmp/modules'),PYTHONDONTWRITEBYTECODE='1')
    for task in ['audit2','replay','lock','results','qa']:
        charge(True)
        print('begin',task,round(used()),flush=True)
        subprocess.run([sys.executable,'-B',src/(task+'.py')],check=True,env=env,timeout=7198-used())
        print('end',task,round(used()),flush=True)
if __name__=='__main__':main()
