from common import *
import ctypes as ct,array
E,M=0xaaa,0xaba
lib=ct.CDLL(str(tmp/'check.dylib'))
assert lib.test_table()==4097
lib.atom.restype=ct.c_uint16
lib.atom_fast.restype=ct.c_uint16
I=ct.c_int
W=ct.c_uint16
class View(ct.Structure):
    _fields_=[('p',W*7),('u',W*7),('h',W*2),('g',ct.c_ubyte)]
class Edge(ct.Structure):
    _fields_=[(n,I) for n in 'pos sweep addr watch kind id left right x y'.split()]+[('raw',W*18)]
for name,t in [('wire',I),('status',I),('words',W),('edges',Edge)]:
    getattr(lib,name).restype=ct.POINTER(t)
def initial(b,inp=0,holes=(),lock=None,slot=None,strip=0):
    n=14*b*b;slots=dict(slot or {})
    for c,v in list({h:E for h in holes}.items())+list((lock or {}).items()):
        x,y=divmod(c,b)
        for l in range(14):slots[(l*b+(b-1-x if l%2 else x))*b+y]=v
    a=(W*n)(*([L[inp]]*n));ban=(I*n)()
    for i,v in slots.items():a[i]=v;ban[i]=1
    lib.init_gate(b,inp,a,ban,strip)
    return slots
def tape(b,rev=False,skip=(),fill=None):
    seq=[]
    for x in range(14*b):
        for y in (range(b-1,-1,-1) if rev else range(b)):
            i=x*b+y
            if i not in skip:seq.append(i)
        if fill and x==fill[0]:seq.append(fill[1])
    return seq+[-1]
def play(seq,strict=0):
    a=array.array('i',seq) if not isinstance(seq,array.array) else seq
    return lib.play((I*len(a)).from_buffer(a),len(a),strict)
def status():return lib.status()[:68]
# b d step pass ne failed last at active stale [seen16] [cnt8] [src8] [bins16] locked same changed attempts
def board():return ct.string_at(lib.words(),4*7*status()[0]**2)
def state():
    out=(I*24)();lib.safe_state(out);return board()+bytes(out)
def edges():
    b,d,step,ps,n=status()[:5]
    return [[e.pos,e.sweep,e.addr,e.watch,e.kind,e.id,e.left,e.right,e.x,e.y,bytes(e.raw).hex()[:4*b]] for e in lib.edges()[:n]]
def view(p,u=None,h=None,g=0,lo=None):
    if lo is None:lo=0 if len(p)==4 else -3
    a=View()
    for seq,field in [(p,a.p),(u if u!=None else [0]*len(p),a.u)]:
        field[:]=[4096]*7
        for i,v in enumerate(seq):field[i+3+lo]=v
    a.h[:]=[(h or {}).get(k,0) if lo<=k<lo+len(p) else 4096 for k in (-2,2)]
    a.g=g
    return a
def mirror(a):return View((W*7)(*a.p[::-1]),(W*7)(*a.u[::-1]),(W*2)(*a.h[::-1]),a.g)
O,N=0,0xef
vectors=[
([E,1,2,3],None,{},N,O),([E,1,2,11],None,{},N,O),([E,238,237,236],None,{},O,N),
([E,1,2,203],None,{},N,O),([E,3,5,6],None,{},N,N),([E,0,0,7],None,{},N,O),
([E,E,0,0x3d3],None,{},N,O),([E,E,E,203],None,{},N,M),([E,E,E,N],None,{},M,N),
([O,O,N,N],None,{},O,O),([N,N,N,O],None,{},O,N),
([E,E]+[N]*5,[E,E]+[O]*5,{},O,M),([E,E]+[N]*5,[E,E]+[O]*5,{-2:E},O,N),
([M,N,N,N],[O,N,N,N],{},O,O),([N,N,N,O],[M,N,N,N],{},O,O),
([M,N,N,N],[O]*4,{},O,N),([E,E]+[N]*5,[E]+[O]*6,{},O,N),
([E,O,O,1,2,3,7],None,{},N,O)]


import ast,random,itertools,collections,time
tree=ast.parse(r50.read_bytes())
lib.rinit()
lib.reference.restype=ct.c_uint64
G=Path('gate1')
def store(name,data):
    (G/name).write_text(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n')
def hist(k):
    names=('mix','stream','cell','hands','scheduled','case')
    scope=dict(random=random,SS=widths,READERS=('P2s','P3s','P2m','P3m'),INPUT=('00','01','10','11'),MASK=(1<<64)-1)
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'frozen-schedule','exec'),scope)
    return scope[k]
def validate(inp,count=None,clean=True):
    log=edges()
    for pair in range(2):
        rows=[[e[:4]+e[5:] for e in log if e[4]==t and e[3]//2==pair] for t in range(3)]
        assert rows[0]==rows[1] and (not clean or rows[0]==rows[2])
        for row in rows:
            if count!=None:assert len(row)==count,(count,len(row))
            v=inp
            for k,e in enumerate(row):
                if k%2==0:v=4*(1-v//4)+(2,2,3,1)[v%4]
                assert e[3]%2==k%2 and e[4]==v
    return log
