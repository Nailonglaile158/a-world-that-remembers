"""Sequential release runner. No module 1/2 grid generation."""
from blocks import *
def run():
 check()
 if BATCH.exists():raise FileExistsError('Use a clean, separate replay copy. Do not overwrite a sealed run.')
 compile_c(source(),'engine')
 tests()
 for stage in ('0H','2H'):
  ref,_=reference(stage=='0H')
  stream(stage,validator(ref))
 build()
 his()
 new()
if __name__=='__main__':run()
