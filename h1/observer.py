"""Exploratory generalization test. Use only P1 readings of the original world."""
import csv
import random
from collections import Counter
from run import OUT, RULES, backgrounds, histories, DELAYS, probe, save

def main():
    with (OUT/'readings.csv').open() as f:
        train = [r for r in csv.DictReader(f) if r['rule']=='main' and r['branch']=='world']
    votes = Counter()
    for row in train:
        votes[row['A1']]+=1
        votes[row['B1']]-=1
    # Test all new backgrounds. Ties and previously unseen patterns vote A.
    test = []
    for idx,bg in backgrounds(1100):
        if idx<=100:
            continue
        for t,z in enumerate(histories(bg,RULES['main']),1):
            if t in DELAYS:
                a,b = (probe(s,t%2,RULES['main'])[1] for s in z)
                test.append(dict(background_id=idx,delay=t,A1=a,B1=b,
                                 guess_A='AB'[votes[a]<0],guess_B='AB'[votes[b]<0]))
    save('holdout.csv',test)
    scores = Counter()
    for r in test:
        scores[r['background_id']]+=int(r['guess_A']=='A')+int(r['guess_B']=='B')-1
    print('Train A minus B per pattern',votes)
    total = sum(scores.values())
    print('Per-background scores relative to 3/6', Counter(scores.values()))
    print('Balanced accuracy', (3000+total)/6000)
    print('Different readings',len({r['background_id'] for r in test if r['A1']!=r['B1']}))
    rng = random.Random(7107)
    nonzero = [v for v in scores.values() if v]
    null = [sum(v*rng.choice((-1,1)) for v in nonzero) for _ in range(10000)]
    print('Randomized labels mean',0.5+sum(null)/60000000,
          'two-sided p',(1+sum(abs(v)>=abs(total) for v in null))/10001)
if __name__=='__main__':
    main()
