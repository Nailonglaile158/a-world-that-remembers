from base import *
import signal
def used():
    z=jread('timer.json')
    # Darwin Python 3.9 monotonic epoch is process local. Pool enforces monotonic internally.
    return z['prior']+z['preflight']+time.time()-z['start']
def charge(dispatch=False):
    v=used()
    if v>= (6900 if dispatch else 7200):raise SystemExit('machine budget blocked')
    return v
def alarm():
    signal.setitimer(signal.ITIMER_REAL,max(.01,7199-charge()))
