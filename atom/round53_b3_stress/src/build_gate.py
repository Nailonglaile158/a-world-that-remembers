from build import *
prepare()
node=ast.parse(r50.read_bytes())
red=next(ast.literal_eval(n.value) for n in node.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='RED')
loop=red[red.index('for(int pass=0;pass<16;pass++){'):red.index('idx++;nmove[pass]')]
with (tmp/'sched.c').open('wb') as f:
    f.write((tmp/'r.c').read_bytes()[:3797])
    f.write(b'\nint schedule(int b,int style,U seed,int *banned,int *hold,int *seq){B=b;U stream=mix(seed);int idx=0;\n')
    f.write(loop.encode()+b'seq[idx++]=i;}}seq[idx++]=-1;}return idx;}\n')
compile_c('check.dylib',['-dynamiclib',src/'gate.c',src/'oracle.c',src/'pairs.c',tmp/'sched.c'])
