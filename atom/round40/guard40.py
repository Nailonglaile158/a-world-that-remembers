"""Check all experiment inputs before any simulation or analysis."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
def check():
    if not __debug__ or sys.version_info<(3,9):raise RuntimeError('use Python 3.9+ without -O')
    raw=(ROOT/'FREEZE.sha256').read_bytes()
    if sha256(raw).hexdigest()!=PIN:raise RuntimeError('freeze changed')
    for line in raw.decode().splitlines():
        h,name=line.split(maxsplit=1)
        if sha256((ROOT/name).read_bytes()).hexdigest()!=h:raise RuntimeError(name)
PIN='98597d612056c570a13f5410a1923a61a9ee59061a89892671f4fa72843381ce'
check()
