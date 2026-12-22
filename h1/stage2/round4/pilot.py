"""Closed-world pilot: truth controls only the three four-point memory marks."""
import csv
import json
from itertools import product
from engine import *
from voter import foundation,flight,PORT


def config():return json.loads((HERE/'layout.json').read_text())


def fixed(cfg):
    s=foundation(cfg['H'])
    for m in cfg['modules']:
        c=tuple(m['center'])
        zt=cfg['H']-128
        zero_helper=(c[0]+2*zt-31,c[1]+2*zt-31)
        for p in ((c[0]-32,c[1]-32),tuple(m['helper']),zero_helper):
            assert p not in s;s.add(p)
    for r in cfg['routes']:
        for turn in r['turns']:
            p=tuple(turn['helper']);assert p not in s;s.add(p)
    return s


def build(cfg,word):
    s=fixed(cfg)
    for value,m in zip(word,cfg['modules']):
        if value=='1':
            x,y=m['center'];pts={(x+a,y+b) for a,b in S}
            assert not s&pts;s|=pts
    return s


def decode_output(h,H):
    code=str(int(PORT in h[H+548]))+str(int(PORT in h[H+544]))
    return code,{'10':'0','01':'1'}.get(code,'?')


def observations(h,cfg):
    reads=[];cores=[]
    for m in cfg['modules']:
        cx,cy=m['center'];a=(cx+32,cy+32);b=(cx-35,cy-35)
        bits=(a in h[64],b in h[64]);reads.append({(True,False):'0',(False,True):'1'}.get(bits,'?'))
        local={(x-cx,y-cy) for x,y in h[64] if abs(x-cx)<=7 and abs(y-cy)<=7}
        cores.append('0' if not local else '1' if local==S else '?')
    handoff=''.join(str(int(tuple(r['target']) in h[cfg['H']])) for r in cfg['routes'])
    return ''.join(reads),''.join(cores),handoff


def write(name,rows):
    with (HERE/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)


def main():
    cfg=config();H=cfg['H'];rows=[]
    for letters in product('01',repeat=3):
        word=''.join(letters);s=build(cfg,word);h=trace(s,H+560)
        code,value=decode_output(h,H);reads,cores,wires=observations(h,cfg)
        row=dict(word=word,points=len(s),code=code,actual=value,reads64=reads,cores64=cores,wires=wires)
        rows.append(row);print('PILOT',row,flush=True)
    write('pilot.csv',rows)


if __name__=='__main__':main()
