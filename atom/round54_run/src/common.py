from pathlib import Path
import struct,hashlib,json,math,sys
from types import SimpleNamespace as NS
root=Path(__file__).resolve().parents[1]
src=root/'src'; tmp=root/'build';dat=root/'stage1'
orig=root.parent/'round53_2b_smoke/src';r50=root.parent/'round50/r50_v3.py'
flags='-O3 -std=c99 -fno-math-errno -ffp-contract=off -DVERSION=3'.split()
sha=lambda b:hashlib.sha256(b).hexdigest()
def digest(f):return sha(Path(f).read_bytes())
def pin():
    assert digest(root.parent/'round54/DESIGN_AND_PREREG_FINAL.md')=='bb78c95ac16a9516f0032e8eb9bafc6d7b013b95afcdd02996d2b106818a679f'
    assert digest(root.parent/'round54/plan.py')=='31209b7902d2435364173714e73f46599be8e6ba7b6ba49a4250ad1e222ce080'
    assert sys.version_info[:3]==(3,9,6)
    assert __debug__ and sys.byteorder=='little'
    assert digest(orig/'atom.c')=='0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d'
    assert digest(orig/'atom.h')=='df96658cc94d1d2ea1d3e04435412d6c403e37a8ceb43a965ad797c7de0886e1'
    assert digest(r50)=='7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af'
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
widths=(6,10,14,18)
