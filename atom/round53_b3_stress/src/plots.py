from analyze import *
def plot(gr):
    def xy(x,y):return f'{x:.2f},{y:.2f}'
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240 836" width="1240" height="836">',
      '<rect width="1240" height="836" fill="#f7f8f4"/>',
      '<g font-family="Helvetica Neue,Arial,sans-serif" fill="#193344">']
    def label(x,y,t,size=14,bold=400,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" font-weight="{bold}" font-size="{size}" text-anchor="{anchor}">{t}</text>')
    label(56,52,'B3   /   Uniform noise under a 25-lap cap',30,700)
    label(57,82,'Mean K   ·   4 environments per width, 4 inputs each   ·   dots are observations, lines are guides',17)
    colors=['#a94026','#e09819','#008579','#27429c']
    for i,col in enumerate(colors):
        out.append(f'<circle cx="{804+i*96}" cy="49" r="6" fill="{col}"/>');label(817+i*96,54,'B = '+str(widths[i]),15,600)
    gs=sorted(set(k[0] for k in gr if k[0]>=6))
    for n,t in enumerate((4,5,2,3)):
        x0=79+598*(n%2);y0=147+328*(n//2)
        label(x0,y0-18,PORT[t]+'    /    '+('correcting' if n<2 else 'exact'),18,650)
        X=lambda p:x0+(p-135)*493/465
        Y=lambda K:y0+235-9.4*K
        out.append(f'<rect x="{x0}" y="{y0}" width="493" height="235" fill="white"/>')
        out.append(f'<rect x="{X(400)}" y="{y0}" width="{X(450)-X(400)}" height="235" fill="#eee8df"/>')
        for val in range(0,26,5):
            y=Y(val)
            out.append(f'<path d="M{x0} {y}h493" stroke="#d9dfe0"/>')
            label(x0-10,y+5,val,13,400,'end')
        for p in (135,200,300,400,450,500,600):label(X(p),Y(0)+22,p,13,400,'middle')
        for b,c in zip(widths,colors):
            pts=[(X(int(COND[g][:-1])),Y(stat(gr[g,b,1,t])['mu'])) for g in gs]
            out.append('<polyline fill="none" stroke="'+c+'" stroke-width="2.1" points="'+' '.join(xy(x,y) for x,y in pts)+'"/>')
            for x,y in pts:out.append(f'<circle cx="{x}" cy="{y}" r="2.8" fill="{c}"/>')
    label(56,790,'Noise per bit (thousand ppm)    /    shaded interval: 400–450k',16,600)
    label(56,815,'135–200k requested grid   ·   225–600k exploratory extension   ·   ceiling and floor observations overlap',14)
    save('pressure.svg','\n'.join(out+['</g></svg>'])+'\n')
