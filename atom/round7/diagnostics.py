"""Round 7. Fixed-denominator statistics; no replanning after a failed history."""
import csv
import math
from fractions import Fraction as F
from collections import Counter,defaultdict
from itertools import combinations
from experiment import P, RULES, RINGS, SYSTEMS, CHECKS, DELAYS, H, guard, load, save

MODES = ('N','P0','P1','J')
PAIRS = list(combinations(range(8),2))
KEYS = ('long_term','multi_bit','post_damage','vs_rule110')


def dist(a,b):
    return sum(x!=y for x,y in zip(a,b))


def modes(rows,mode):
    return [(r['P0']+r['P1'] if r['P0'] and r['P1'] else '') if mode=='J'
            else r[mode] for r in rows]


def measure(rows):
    result = dict(failures={h:r['status'] for h,r in zip(H,rows) if r['status']!='ok'})
    states = [r['state'] for r in rows]
    result['state_distinct'] = len(set(states)) if all(states) else None
    for name in MODES:
        bits = modes(rows,name)
        result[name] = None
        if all(bits):
            weights = [dist(bits[i],bits[j]) for i,j in PAIRS]
            d = len(set(bits))
            result[name] = dict(distinct_8=d,bits=math.log2(d),hamming_sum=sum(weights),
                                hamming_mean=sum(weights)/28,nonzero_pairs=sum(x>0 for x in weights))
    result['interaction'] = None
    if result['J']:
        masks = [int(r['P0'],2)^int(r['P1'],2) for r in rows]
        c = [bin(masks[i]^masks[j]).count('1') for i,j in PAIRS]
        result['interaction'] = dict(positive=sum(x>0 for x in c),total=sum(c),mean=sum(c)/28,weights=c)
    return result


def identity(before,after):
    matches = []
    for i,s in enumerate(after):
        ds = [dist(s,z) for z in before]
        nearest = [H[j] for j,x in enumerate(ds) if x==min(ds)]
        credit = F(int(H[i] in nearest),len(nearest))
        matches.append(dict(history=H[i],nearest=nearest,minimum=min(ds),own=ds[i],
                       unique=credit==1,credit=str(credit),clean_unique=before.count(before[i])==1))
    strict = sum(x['unique'] for x in matches)
    fraction = sum(F(x['credit']) for x in matches)
    return dict(matches=matches,strict=strict,strict_rate=strict/8,fractional=float(fraction),
                fractional_rate=float(fraction/8),same=sum(x['own']==0 for x in matches),
                clean_unique=sum(x['clean_unique'] for x in matches))


def memory_group(row,read,hist):
    i = row['id']
    group = dict(id=i,system=row['system'],seed=row['seed'],status='ok')
    if not row['histories']:
        return dict(group,status='insufficient_sites')
    group['initial_distinct'] = len(set(row['histories'].values()))
    group['explosions'] = {h:hist[i,h]['explosion'] for h in H if hist[i,h]['explosion'] is not None}
    clean = {str(t):[read[i,'clean',h,t] for h in H] for t in DELAYS}
    injured = [read[i,'injured',h,512] for h in H]
    group['clean'] = {k:measure(q) for k,q in clean.items()}
    group['injured'] = measure(injured)
    classes = [hist[i,h]['damage'].get('class_128',hist[i,h]['damage']['status']) for h in H]
    group['damage'] = dict(zip(H,classes))
    group['damaged_distinct_8'] = {m:(group['injured'][m] or {}).get('distinct_8') for m in MODES}
    group['identity'] = {}
    flags = []
    for m in MODES:
        a,b = modes(clean['512'],m),modes(injured,m)
        if not all(a+b):
            continue
        group['identity'][m] = identity(a,b)
        if len(set(b))==1:
            n = classes.count('self_healed_128')
            tag = '失忆式自愈' if n==8 else 'mixed_healed' if n else 'single_output'
            flags.append(dict(mode=m,label=tag,new_collapse=len(set(a))>1,healed=n))
    group['single_output_flags'] = flags
    return group


def read_summary(groups,window):
    data = [(x['injured'] if window=='injured' else x['clean'][window])
            for x in groups if x['status']=='ok']
    result = dict(state_distinct=sum(x['state_distinct'] or 0 for x in data)/15)
    for m in MODES:
        good = [x[m] for x in data if x[m]]
        values = [x['distinct_8'] for x in good]
        out = dict(valid=len(good),distinct_total=sum(values),mean_distinct=sum(values)/15,
                   mean_log2=sum(x['bits'] for x in good)/15,
                   nonzero_pairs=sum(x['nonzero_pairs'] for x in good)/15,
                   mean_hamming=sum(x['hamming_sum'] for x in good)/420,
                   all_eight=values.count(8),complete_mean=sum(values)/len(values) if values else None)
        if m in ('N','J') and window in ('256','512') and groups[0]['system'] in RULES:
            e = F(math.prod(values),2**15) if len(values)==15 else F(0)
            out.update(E=float(e),p_bound=float(1/e) if e>1 else 1,significant=e>=160)
        result[m] = out
    c = [x['interaction'] for x in data if x['interaction']]
    result.update(C_positive_total=sum(x['positive'] for x in c),
                  C_positive=sum(x['positive'] for x in c)/15,C_mean=sum(x['total'] for x in c)/420,
                  gaps_vs_N={k:(result[k]['distinct_total']-result['N']['distinct_total'])/15
                             for k in ('P0','P1','J')})
    return result


def retention(groups):
    result = {}
    for m in MODES:
        all_matches = defaultdict(list)
        for g in groups:
            if m not in g.get('identity',{}):
                continue
            for x in g['identity'][m]['matches']:
                all_matches['all'].append(x)
                all_matches[g['damage'][x['history']]].append(x)
        result[m] = {}
        for tag,items in all_matches.items():
            n = 120 if tag=='all' else len(items)
            strict = sum(x['unique'] for x in items)
            result[m][tag] = dict(den=n,valid=len(items),strict=strict,strict_rate=strict/n,
                 fractional_rate=float(sum(F(x['credit']) for x in items)/n),
                 exact=sum(x['own']==0 for x in items),clean_unique=sum(x['clean_unique'] for x in items))
    return result


def profile(rows):
    result = dict(n=len(rows),classes=Counter(r['damage'].get('class_256',r['damage']['status']) for r in rows))
    for t in (16,64,128,256):
        scores = [x['damage'].get('spread_'+str(t)) for x in rows]
        result['mean_spread_'+str(t)] = sum(s if s is not None else 1 for s in scores)/len(rows) if rows else None
    return result


def long_summary(rows):
    result = {}
    for h in map(str,CHECKS):
        g = [r['checkpoints'][h] for r in rows]
        result[h] = dict(classes=Counter(x['classification'] for x in g),
                         unrepeated=sum(not x['repeat'] and x['classification']!='runaway_explosion' for x in g),
                         periods=Counter(str(x['repeat'][2]) for x in g if x['repeat']))
    result['fixed15'] = profile([x for x in rows if x['cohort']])
    if rows[0]['system'] in RULES:
        for h in ('384','512'):
            q = [x for x in rows if x['checkpoints'][h]['classification']=='living_folded']
            result['active_'+h] = dict(profile(q),ids=[x['id'] for x in q],
                retention_rate=(sum(x['checkpoints']['2048']['classification']=='living_folded' for x in q)/len(q) if q else None),
                retained=[x['id'] for x in q if x['checkpoints']['2048']['classification']=='living_folded'],
                late_failures={x['id']:x['late_failure'] for x in q if x['late_failure']},
                strict_lost=[x['id'] for x in q if x['damage'].get('class_64')=='true_localized_64'
                             and x['damage'].get('class_256')!='true_localized_256'])
    return result


def scorecard(rows,g):
    fixed = [r for r in rows if r['cohort']]
    assert len(fixed)==15
    end = [r['checkpoints']['2048'] for r in fixed]
    damages = [x['damage'] for x in fixed]
    def spread(d):
        if len(d.get('curve',[]))<257:
            return F(1)
        x = d['curve'][256]
        return F(x['diff'],x['den'])
    strict = sum(d.get('class_256')=='true_localized_256' for d in damages)
    metrics = dict(unrepeated=F(sum(not x['repeat'] and x['classification']!='runaway_explosion' for x in end),15),
                   nonshort=F(sum(x['classification'] not in ('runaway_explosion','frozen','short_cycle') for x in end),15),
                   localized=F(strict,15),healed_or_local=F(strict+sum(d.get('class_256')=='self_healed_256'
                       for d in damages),15),spread_256=sum(map(spread,damages))/15)
    for t in ('256','512'):
        for m in ('N','J'):
            metrics[m+t] = F(g['memory'][t][m]['distinct_total'],15)
        metrics['C_pairs'+t] = F(g['memory'][t]['C_positive_total'],15)
    for m in ('N','J'):
        metrics['injured_'+m] = F(g['injured'][m]['distinct_total'],15)
        metrics['identity_'+m] = F(g['identity'][m]['all']['strict'],120)
    assert len(metrics)==15
    return metrics


def contest(left,right):
    out = dict(win=[],loss=[],tie=[])
    for k,a in left.items():
        delta = (a-right[k])*(-1 if k=='spread_256' else 1)
        out['win' if delta>0 else 'loss' if delta<0 else 'tie'].append(k)
    return out


def judge(g,vs):
    a = g['survival']
    live = a['active_512']
    kept = len(live['retained'])
    fails = (not live['n'] or 5*kept<4*live['n'] or g['late_explosions'] or g['slow_blenders'])
    passed = (kept==live['n'] and not a['2048']['classes']['runaway_explosion'] and
              live['classes']['true_localized_256'] and not live['strict_lost'])
    long = 'FAIL' if fails else 'PASS' if passed else 'PARTIAL'
    b = g['memory']
    passed = all(b[t][m]['significant'] and b[t][m]['distinct_total']>=60
                 for t in ('256','512') for m in ('N','J'))
    partial = any(all(b[t][m]['distinct_total']>30 for t in ('256','512')) for m in ('N','J'))
    mem = 'PASS' if passed else 'PARTIAL' if partial else 'FAIL'
    strict = [g['identity'][m]['all']['strict'] for m in ('N','J')]
    after = [g['injured'][m]['distinct_total'] for m in ('N','J')]
    passed = (min(strict)>=90 and min(after)>=60 and
              all(10*g['injured'][m]['distinct_total']>=9*b['512'][m]['distinct_total'] for m in ('N','J'))
              and not any(z['label']=='失忆式自愈' and z['mode'] in ('N','J') for z in g['single_output_flags']))
    hurt = 'PASS' if passed else 'FAIL' if max(strict)<=15 or max(after)<=30 else 'PARTIAL'
    diffs = [len(x['win'])-len(x['loss']) for k,x in vs.items() if k.startswith('R110')]
    ext = 'PASS' if min(diffs)>0 else 'FAIL' if max(diffs)<0 else 'PARTIAL'
    return dict(zip(KEYS,(long,mem,hurt,ext)))


def summarize(data,rows,read):
    hist = {(x['id'],x['history']):x for x in data['hist'] if 'history' in x}
    groups = [memory_group(r,read,hist) for r in rows if r['cohort']]
    table,metrics = {},{}
    for rule in SYSTEMS:
        q = [x for x in groups if x['system']==rule]
        r = [x for x in data['long'] if x['system']==rule]
        assert len(q)==15
        g = dict(survival=long_summary(r),
                 memory={str(t):read_summary(q,str(t)) for t in DELAYS},
                 injured=read_summary(q,'injured'),identity=retention(q),
                 single_output_flags=[dict(z,id=x['id']) for x in q for z in x.get('single_output_flags',[])],
                 inadequate=[x['id'] for x in q if x['status']!='ok'],
                 history_explosions={x['id']:x['explosions'] for x in q if x.get('explosions')},
                 late_explosions=[x['id'] for x in r if (x['explosion'] or 0)>512],
                 slow_blenders=[x['id'] for x in r if x['damage'].get('class_64')=='true_localized_64'
                                and x['damage'].get('class_256')=='chaotic_blender_256'])
        metrics[rule] = scorecard(r,g)
        g['benchmark'] = {k:float(v) for k,v in metrics[rule].items()}
        table[rule] = g
    contests = {r:{c:contest(metrics[r],metrics[c]) for c in RINGS} for r in RULES}
    decisions = {r:judge(table[r],contests[r]) for r in RULES}
    decisions['overall'] = {k:decisions['G2a'][k] if decisions['G2a'][k]==decisions['G2b'][k]
                            else 'PARTIAL' for k in KEYS}
    a30 = next(x for x in data['long'] if x['id']=='a30')
    detail = dict(a30['damage'])
    curve = detail.pop('curve')
    detail['slow_blender'] = '慢搅拌机露馅' if (detail['spread_256'] or 0)>0.5 else False
    detail['frames'] = {str(k):curve[k] for k in (16,64,128,256) if k<len(curve)}
    summary = dict(verdicts=decisions,table=table,comparisons=contests,a30=detail)
    compact = []
    for x in data['long']:
        d = {k:v for k,v in x['damage'].items() if k!='curve'}
        compact.append(dict(x,damage=d))
    return summary,dict(summary,long_runs=compact,groups=groups)


def run():
    guard()
    with (P/'readings.csv').open() as f:
        read = {(x['input_id'],x['task'],x['history'],int(x['delay'])):x for x in csv.DictReader(f)}
    summary,diag = summarize(load('trajectories.json'),load('inputs.json'),read)
    save('summary.json',summary)
    save('diagnostics.json',diag)
    print(summary['verdicts'])
    guard()


if __name__=='__main__':
    run()
