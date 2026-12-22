"""Read-only post-review comparison of the two round 15 implementations."""
import csv
import sys
from pathlib import Path

import action

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'agy' / 'fifteenth'))
import blind_sim
from compare_stage2 import map_action, map_test264


def read(name):
    with (HERE / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def compare(signal, variant, start, edit=''):
    result = blind_sim.simulate_case(signal, variant, start, edit)
    path = action.trace(blind_sim.parse_points(start), edit)
    assert result['count_ok'] and result['rev_ok']
    assert len(path) == len(result['frames']) == 265
    for t, (left, right) in enumerate(zip(path, result['frames'])):
        assert left == right, (signal, variant, t, sorted(left ^ right))
    return result


def main():
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    inputs = read('cases.csv')
    outputs = read('results.csv')
    snapshots = read('frames.csv')
    assert len(inputs) == len(outputs) == 24 and len(snapshots) == 51
    results = {(r['signal'], r['variant']): compare(**r) for r in inputs}
    assert len(results) == len({(r['signal'], r['variant']) for r in outputs}) == 24
    for row in outputs:
        key = row['signal'], row['variant']
        r = results[key]
        expected = dict(n0=str(r['start_count']), n264=str(r['end_count']),
                        out128=blind_sim.fmt_pts(r['ring128_points']), action=map_action(r),
                        test264=map_test264(r))
        for t in (64, 208, 264):
            expected[f't{t}'] = r['center'][t]['label']
        for column, value in expected.items():
            assert row[column] == value, (key, column, row[column], value)
    assert len({(r['signal'], r['t']) for r in snapshots}) == 51
    for row in snapshots:
        key = row['signal'], 'main'
        t = int(row['t'])
        assert results[key]['frames'][t] == blind_sim.parse_points(row['occupied']), (key, t)
    print('Matched 24 x 265 frames, 24 x 8 output fields and 51 archived snapshots.')

    # The two +16 probes differ at the first sample in AGY section 5.2.
    base = results['missing', 'main']['frames'][0]
    for signal, y, label in (('0', 29, 'OTHER(5)'), ('1', 25, '10')):
        start = blind_sim.fmt_pts(base | {(31 + 16, y + 16)})
        delayed = compare('late_' + signal + '+16', 'probe', start)
        assert delayed['center'][64]['label'] == label

    # A turn is triggered before the delayed 1 hits B.
    # The ensuing return reaches A later. Check the block before and after each hit.
    start = base | {(31 + 128, 25 + 128)}
    late = compare('late_1+128', 'probe', blind_sim.fmt_pts(start))
    frames = late['frames']
    assert {(41, -40), (42, -40)} <= frames[137] & frames[138]
    assert (35, -34) in frames[144]
    assert {(9, 4), (10, 4)} <= frames[149] and (10, 2) in frames[150]
    assert action.local(frames[160]) == action.A
    assert {(1, 0), (2, -1)} <= frames[177] and {(1, -1), (2, 0)} <= frames[178]
    assert all(late['center'][t]['label'] == '00' for t in (208, 264))
    print('late_1+128: turn at 137, B hit at 149, A hit at 177, empty at 208 and 264.')


if __name__ == '__main__':
    main()
