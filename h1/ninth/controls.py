"""Counterfactuals with the same initial layout as the unprobed primary runs."""
from relay import CORES, MESSAGE, BACK, tr, state, checked, prepare, save, encode


def experiment(n, key, i, action, suppress=False):
    other = 'B' if key == 'A' else 'A'
    skip = i if action == 'no_trigger' else None
    z, loc, times, end = prepare(n, key, False, skip)
    changes, snapshots = [], []
    if action == 'no_trigger':
        changes.append((0,'omit_trigger',i))
    if action == 'swap_memory':
        changes.append((times[i]+48, 'swap_memory', i))
    if action in ('swap_pair', 'block'):
        changes.append((times[i]+112, action, i))
    first_new = i if action == 'swap_memory' else i+1
    if suppress:
        # Each new sender also emits a backwards pair of the new type.
        for j in range(first_new, n-1):
            changes.append((times[j]+112, 'stop_back', j))
    edits = {t: (act,j) for t,act,j in changes}
    checkpoints = {t+48 for t in times}
    snapshots_before = ''
    details = []
    for t in range(end+1):
        if t in checkpoints:
            snapshots.append(state(z,loc,t))
        if t in edits:
            act,j = edits[t]
            before = state(z,loc,t)
            if not snapshots_before:
                snapshots_before = before
            remove, add = set(), set()
            if act == 'swap_memory':
                remove, add = [tr(CORES[k],loc[j]) for k in (key,other)]
            if act in ('swap_pair', 'block'):
                remove = tr(MESSAGE[key], loc[j]+46)
                if act == 'swap_pair':
                    add = tr(MESSAGE[other], loc[j]+46)
            if act == 'stop_back':
                remove = tr(BACK[other], loc[j])
            assert remove <= z and not ((z-remove) & add)
            z = (z-remove) | add
            details.append(f'{t} {act} site {j+1} [{encode(remove)}] -> [{encode(add)}]')
        if t < end:
            z = checked(z, t)
    final = state(z,loc,end)
    if action in ('block','no_trigger'):
        assert i == n-2 and final == key*(n-1)+'S'
    elif suppress:
        assert final == key*first_new + other*(n-first_new)
    else:
        assert final[first_new:] == other*(n-first_new)
    return dict(n=n, input=key, site=i+1, action=action, stop_back=int(suppress),
                before=snapshots_before, at_write=' '.join(snapshots), end=end, final=final,
                interventions=' | '.join(details))


def main():
    rows = []
    for n in (3, 5):
        for key in 'AB':
            for action in ('no_trigger', 'block'):
                rows.append(experiment(n, key, n-2, action))
            for i in range(n-1):
                for action in ('swap_pair', 'swap_memory'):
                    for suppress in (False, True):
                        if suppress and (i == 0 and action == 'swap_memory' or
                                         i == n-2 and action == 'swap_pair'):
                            continue
                        rows.append(experiment(n, key, i, action, suppress))
    save('controls', rows)
    print(len(rows), 'counterfactuals checked')


if __name__ == '__main__':
    main()
