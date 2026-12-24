from run import *
from statistics import mean
for file in sorted((P/sys.argv[1]).glob('*.bin')):
    print(file.stem,end=' ')
    for j in read(file.read_bytes()):
        v=[q.full.v for q in j.boards]
        print('%s:%.2f/%.2f %.1f%%'%(j.arm,*(mean(q.scores[i].K for q in j.boards) for i in (4,5)),100*sum(x['REJECT'] for x in v)/sum(x['AOK'] for x in v)),end=' ')
    print()
