from fixture import *
lib.schedule.argtypes=[I,I,ct.c_uint64,ct.POINTER(I),ct.POINTER(I),ct.POINTER(I)]
def schedule(c,slots):
    b=c['B'];n=b*b*14
    ban=(I*n)();hold=(I*n)()
    for z in slots:ban[z]=1
    for i in c['held']:hold[i]=1
    seq=array.array('i',[0])*(16*(n+1))
    end=lib.schedule(b,c['style'],c['seed'],ban,hold,(I*len(seq)).from_buffer(seq))
    del seq[end:]
    return seq
