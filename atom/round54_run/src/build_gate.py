from build import *
prepare()
node=ast.parse(r50.read_bytes())
red=next(ast.literal_eval(n.value) for n in node.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='RED')
loop=red[red.index('for(int pass=0;pass<16;pass++){'):red.index('idx++;nmove[pass]')]
with (tmp/'sched.c').open('wb') as f:
    f.write((tmp/'r.c').read_bytes()[:3797])
    f.write(b'\nint schedule(int b,int style,U seed,int *banned,int *hold,int *seq){B=b;U stream=mix(seed);int idx=0;\n')
    f.write(loop.encode()+b'seq[idx++]=i;}}seq[idx++]=-1;}return idx;}\n')
compile_c('check.dylib',['-dynamiclib',src/'gate.c',src/'oracle.c',src/'pairs.c',tmp/'sched.c',src/'cert.c',src/'pages.c',tmp/'r.c','-install_name','@loader_path/check.dylib'])
subprocess.run(['clang',*flags,'-I'+str(orig),'-I'+str(tmp),'-E',src/'b.c','-o',tmp/'physics.i'],check=True)
subprocess.run(['clang',*flags,'-include','stddef.h','-I'+str(orig),src/'s1_worker.c',tmp/'check.dylib','-o',tmp/'pool'],check=True)
info=dict(flags=flags,compiler=subprocess.check_output(['clang','--version']).decode(),python=sys.version,
          machine=subprocess.check_output(['sysctl','machdep.cpu.brand_string','hw.ncpu','hw.memsize']).decode(),
          binary={x:digest(tmp/x) for x in ('r.c','physics.i','balls.inc','pool','check.dylib')})
(root/'gate1/build.json').write_text(json.dumps(info,indent=2)+'\n')
