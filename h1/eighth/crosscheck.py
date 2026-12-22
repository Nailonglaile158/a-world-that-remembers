"""Use AGY's independent update to replay the full trajectories frame by frame."""
import sys
from transfer import HERE, cases

sys.path.insert(0, str(HERE.parent / 'agy' / 'eighth'))
from fixed_r import step


def replay(h, changed_at=None):
    for t, (a, b) in enumerate(zip(h, h[1:])):
        if t+1 != changed_at:
            assert step(a, t % 2) == b
            assert step(b, t % 2) == a
    return len(h) - 1 - int(changed_at is not None)


def main():
    total = count = 0
    for h, _, changed in cases():
        total += replay(h, changed)
        count += 1
    print(f'AGY step: {count} trajectories, {total} natural transitions checked both ways.')


if __name__ == '__main__':
    main()
