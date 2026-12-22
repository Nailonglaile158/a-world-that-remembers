"""Read the saved records without importing the simulator or the routing helpers."""
import csv
from collections import Counter
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent/'results'


def rows(name):
    with (ROOT/(name+'.csv')).open() as fp:
        return list(csv.DictReader(fp))


def arrival(t):
    k,within = divmod(int(t)-1241,768)
    i,code = divmod(within,40)
    assert 0<=k<8 and 0<=i<8 and code in (0,2)
    return i+1,7-k,str(1-code//2)


def main():
    cases = set(product(range(1,9),range(8),'01'))
    fixed = rows('fixed')
    assert len(fixed)==160
    seen = []
    for r in fixed:
        i = int(r['column'])-1
        n = int(r['before'][i])
        expected = r['word'][i]
        assert r['restored']==r['word'] and int(r['slot'])==8-n
        assert [int(x)-int(y) for x,y in zip(r['after'],r['before'])]==[int(j==i) for j in range(8)]
        if r['probes']=='1':
            assert r['detected']==expected
            assert arrival(r['arrival'])==(i+1,n,expected)
            seen.append(arrival(r['arrival']))
        else:
            assert not r['detected'] and not r['arrival']
    assert Counter(seen)==Counter(cases)
    recorded = rows('record')
    assert len(recorded)==136
    seen = []
    for r in recorded:
        c = int(r['column'])
        b = r['word'][c-1]
        assert {'11':'-','01':'0','10':'1'}[r['remaining']]==b
        if b!='-':
            assert b==r['result']==r['detector']
            assert arrival(r['arrival'])==(c,int(r['prior']),b)
            seen.append(arrival(r['arrival']))
        else:
            assert r['result']=='missing' and not r['arrival']
    assert Counter(seen)==Counter(cases)
    for name in ('controls','local'):
        data = rows(name)
        if name=='controls':
            assert len(data)==544
            print('exact',Counter((r['layout'],r['extra_gap']) for r in data if int(r['exact'])))
        else:
            assert sum(int(r['tested']) for r in data if r['extra']=='32')==5600
            assert all(int(r['overlaps'])==0 for r in data if r['extra']=='32')
    data = rows('chain')
    assert len(data)==10
    for r in data:
        assert r['word']==r['restored']
        assert r['counts']==''.join(str(r['order'].count(str(j))) for j in range(1,9))
        assert int(r['last_slot'])==8-int(r['prior'])
        assert arrival(r['arrival'])==(8,r['order'][:-1].count('8'),r['word'][7])
        assert r['remaining']==('10' if r['word'][7]=='1' else '01')
    assert {int(r['prior']) for r in data if r['word']=='10010111'}==set(range(8))
    print('checked records across five CSV files')


if __name__=='__main__':
    main()
