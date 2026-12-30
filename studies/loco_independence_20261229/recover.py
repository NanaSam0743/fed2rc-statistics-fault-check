#!/usr/bin/env python3
"""Merge saved shard rows + rerun rows + log-recovered cells.
Workers 2/3 were killed by a service restart during their final
joint_smart construction; their second-dataset rows were in memory
only, but every completed cell was logged with arm accuracies (2dp).
Saved rows take precedence; log cells fill gaps only."""
import ast, glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
rows = {}
def add(r, source):
    key = (r['ds'], r['seed'], r['dist'], r['cond'])
    if key not in rows:
        r = dict(r); r.setdefault('source', source)
        rows[key] = r
for p in sorted(glob.glob(os.path.join(HERE, 'result_primary_shard*.json'))):
    for r in json.load(open(p))['rows']:
        add(r, 'saved_shard')
p = os.path.join(HERE, 'result_rerun_missing.json')
if os.path.exists(p):
    for r in json.load(open(p))['rows']:
        add(r, 'rerun_after_restart')
pat = re.compile(r"^(\S+) (\d+) (iid|noniid) (honest|labelflip|joint_smart) "
                 r"(\{.*\}) cpu (\d+)$")
n_log = 0
for s in range(4):
    for line in open(os.path.join(HERE, f'worker{s}.log')):
        m = pat.match(line.strip())
        if not m:
            continue
        ds, seed, dist, cond, accs, cpu = m.groups()
        acc = {k: (None if v is None else v / 100.0)
               for k, v in ast.literal_eval(accs).items()}
        key = (ds, int(seed), dist, cond)
        if key not in rows:
            rows[key] = dict(ds=ds, seed=int(seed), dist=dist, cond=cond,
                             acc=acc, source='log_recovered_2dp')
            n_log += 1
out = sorted(rows.values(), key=lambda r: (r['ds'], r['seed'], r['dist'], r['cond']))
json.dump(out, open(os.path.join(HERE, 'rows_merged.json'), 'w'), indent=1)
from collections import Counter
print('merged rows', len(out), Counter(r['source'] for r in out))
print('log-recovered added', n_log)
missing = []
for ds in ("ECG200 FreezerRegularTrain GunPointAgeSpan GunPointMaleVersusFemale "
           "GunPointOldVersusYoung Ham PowerCons WormsTwoClass").split():
    for seed in (170, 171, 172):
        for dist in ('iid', 'noniid'):
            for cond in ('honest', 'labelflip', 'joint_smart'):
                if (ds, seed, dist, cond) not in rows:
                    missing.append((ds, seed, dist, cond))
print('missing cells', missing)
