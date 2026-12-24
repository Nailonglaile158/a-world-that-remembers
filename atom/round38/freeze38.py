"""Shared entry check, before importing any experiment engine."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
def check():
    if not __debug__ or sys.version_info<(3,9):raise RuntimeError('Python 3.9+ without -O required')
    payload=(ROOT/'FREEZE.sha256').read_bytes()
    if sha256(payload).hexdigest()!=PIN:raise RuntimeError('FREEZE.sha256 changed')
    for line in payload.decode().splitlines():
        h,n=line.split()
        if sha256((ROOT/n).read_bytes()).hexdigest()!=h:raise RuntimeError(n)
PIN='47f10ffdf7ebcc662affe70f9a4e365c1ab73afef8314b17017992d9753c230c'
check()
