"""Offline processing for a clean copy after stages.py. Never run over a sealed delivery."""
from tables51 import *
import verify51,audit_archive
def independent():
 results={}
 for name,test in [('0N',audit_archive.test0),('3',audit_archive.test3),('4',audit_archive.test4)]:
  tic=time.monotonic()
  results[name]=dict(test(),seconds=time.monotonic()-tic)
  print(name,results[name],flush=True)
 put(BATCH/'independent.json',results)
def post():
 import micro51,prefix51,export51,widths51,mechanism51
 if (BATCH/'manifest.json').exists():raise RuntimeError('sealed archive')
 assert all(read(BATCH/f'{s}.json')['passed'] for s in GROUPS)
 build();compile_c(Path('tape.c').read_bytes(),'tape')
 compare0();factor()
 for s in ('3micro','3','4'):prefix51.process(s)
 for s in GROUPS:export51.export(s)
 for s in ('3','4'):widths51.widths(s)
 micro51.m1();micro51.witness();mechanism51.analyse();mechanism51.paired4()
 extra_tables();verify51.verify_all();independent()
if __name__=='__main__':post()
