"""Recompute pass counts, speedups and course-style performance gains from the saved runs."""
import json
import math
import statistics
from pathlib import Path

root = Path(__file__).resolve().parent / 'results'
for path in sorted(root.glob('*p2*.json')):
    rows = json.loads(path.read_text())['tasks']
    print(path.stem)
    for split in ('public-', 'probe-'):
        group = [r for r in rows if r['id'].startswith(split)]
        print(' ', split, 'count', len(group), 'visible', sum(r['visible_pass'] for r in group),
              'independent', sum(bool(r.get('independent_pass')) for r in group))
transfer = json.loads((root / 'acp-transfer-7b.json').read_text())['tasks']
print('acp-transfer-7b', [(r['id'], r['visible_pass'], r['independent_pass']) for r in transfer])
for run in sorted(root.glob('*p4')):
    print(run.name)
    for name in ('cases.json', 'additional_cases.json', 'second_mix.json'):
        file = run / name
        if not file.exists():
            continue
        d = json.loads(file.read_text())
        assert d['finished']
        gains = []
        speedups = []
        for row in d['performance']:
            if row.get('correct'):
                speedup = statistics.median(row['baseline_seconds']) / statistics.median(row['candidate_seconds'])
                speedups.append(round(speedup, 3))
                gains.append(min(1, max(0, math.log2(speedup))))
            else:
                speedups.append(None)
                gains.append(0)
        print(' ', name, 'correct', sum(r['passed'] is True for r in d['correctness']), '/', d['correctness_required'],
              'speedups', speedups, 'mean clipped gain', round(statistics.mean(gains), 3))
