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
    assert digest(root.parent/'round53/DESIGN_AND_PREREG_FINAL.md')=='da0e57be9766f1eb2ec05d2fad20c8eb4bf805a80dcdad991a903928c6a700f0'
    assert digest(root.parent/'round53/plan.py')=='c228ecaa6395c5894fe0cf8f07c7cab96c5c53b42f99dcb68c6fe7b80cb76512'
    assert sys.version_info[:3]==(3,9,6)
    assert __debug__ and sys.byteorder=='little'
    assert digest(orig/'atom.c')=='0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d'
    assert digest(orig/'atom.h')=='df96658cc94d1d2ea1d3e04435412d6c403e37a8ceb43a965ad797c7de0886e1'
    assert digest(r50)=='7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af'
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
widths=(6,10,14,18)
