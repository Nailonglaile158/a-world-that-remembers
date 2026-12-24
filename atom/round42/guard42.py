"""Pin the preregistration manifest before importing any experimental module."""
from pathlib import Path
import sys,hashlib
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
def check():
    if not __debug__ or sys.version_info<(3,9):raise RuntimeError('Requires Python >=3.9 without -O')
    data=(ROOT/'FREEZE.sha256').read_bytes()
    if hashlib.sha256(data).hexdigest()!=PIN:raise RuntimeError('Manifest changed')
    for line in data.decode().splitlines():
        h,f=line.split()
        if hashlib.sha256((ROOT/f).read_bytes()).hexdigest()!=h:raise RuntimeError(f)
PIN='496159c1a346082ff1f27d7893e31fdb505bf9dffba2ec57b309cbf324f30e8e'
check()
