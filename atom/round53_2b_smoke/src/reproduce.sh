#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
target=$(mktemp -d "$PWD/build/rerun.XXXXXX")
echo "$target"
cp -R src "$target/"
cd "$target"
mkdir build data
export TMPDIR="$PWD/build" CLANG_MODULE_CACHE_PATH="$PWD/build/modules" PYTHONDONTWRITEBYTECODE=1
python3 -B src/build.py
for v in 1 2 3; do python3 -B src/gates.py "$v"; done
python3 -B src/audit.py 3
python3 -B src/prob.py
python3 -B src/run.py pilot
python3 -B src/run.py main 4
python3 -B src/run.py control 4
python3 -B src/calibrate.py
python3 -B src/widths.py
clang -O3 -std=c99 -fno-math-errno -ffp-contract=off -Ibuild -Isrc src/ablate.c src/atom.c build/r.c -o build/ablate
build/ablate > data/ablation.csv
python3 -B src/review.py pilot main control validation widths
python3 -B src/replay.py
python3 -B src/report.py
python3 -B src/verify.py
# Compare data only. Manifests also contain wall times and development snapshots.
for f in data/*/*.bin data/*.csv data/*.json SMOKE_REPORT.md; do cmp "$f" "../../$f"; done
