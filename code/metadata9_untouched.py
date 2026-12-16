"""Metadata/labels-only verification of the Step 2+3 untouched list.

Reads only train counts and train labels from the archive (the label after the
last ':' on each @data line); feature values are never parsed or inspected,
and no test file is opened. Rule: protocol_joint_step23_frozen.md.
"""
import zipfile, json, os, sys
import numpy as np
import run4 as R4, run6 as R6
from common import DS, BASE

EXPECTED = "ACSF1 FacesUCR Fish GesturePebbleZ1 GesturePebbleZ2 Haptics InlineSkate InsectWingbeatSound MixedShapesSmallTrain OSULeaf Phoneme Plane SmoothSubspace Trace Worms".split()

def train_labels(z, name):
    txt = z.read(f"{name}/{name}_TRAIN.ts").decode('utf-8', errors='ignore')
    lines = txt.splitlines()
    i = [j for j, l in enumerate(lines) if l.strip().lower() == '@data'][0]
    labs = []
    for l in lines[i+1:]:
        l = l.strip()
        if l:
            labs.append(l.rsplit(':', 1)[1].strip())
    classes = sorted(set(labs)); mp = {c: k for k, c in enumerate(classes)}
    return np.array([mp[c] for c in labs]), len(classes)

def main():
    z = zipfile.ZipFile(os.path.join(BASE, 'ucr.zip'))
    names = sorted({n.split('/')[0] for n in z.namelist() if n.endswith('_TRAIN.ts')})
    used = {'large12': list(DS), 'development24': list(R4.DS2), 'confirmatory21': list(R6.DS_CONF)}
    all_used = [d for v in used.values() for d in v]
    out = dict(archive_total=len(names), used_counts={k: len(v) for k, v in used.items()},
               used_total=len(all_used), used_unique=len(set(all_used)),
               used_not_in_archive=sorted(set(all_used) - set(names)),
               band_100_249=[], included=[], excluded=[])
    for name in names:
        y, C = train_labels(z, name)
        if not (100 <= len(y) <= 249):
            continue
        rec = dict(ds=name, n_train=int(len(y)), C=int(C),
                   class_counts=np.bincount(y).astype(int).tolist())
        out['band_100_249'].append(rec)
        if name in set(all_used):
            which = [k for k, v in used.items() if name in v]
            out['excluded'].append({**rec, 'reason': f'previously used ({",".join(which)})'})
            continue
        fails = []
        for seed in range(5):
            for dc, (dist, beta) in enumerate([('iid', None), ('noniid', .5), ('severe', .1)]):
                try:
                    R4.partition(y, 10, beta, np.random.default_rng(5000 + seed*10 + dc), 5)
                except RuntimeError:
                    fails.append(dict(seed=seed, dist=dist))
        if fails:
            out['excluded'].append({**rec, 'reason': 'partition failed within 20000-attempt cap',
                                    'failed_partitions': fails})
        else:
            out['included'].append(rec)
    out['included_names'] = [r['ds'] for r in out['included']]
    out['expected'] = EXPECTED
    out['match'] = out['included_names'] == EXPECTED
    json.dump(out, open('metadata9_untouched.json', 'w'), indent=1)
    lines = []
    lines.append(f"archive datasets with TRAIN file: {out['archive_total']}")
    lines.append(f"used: {out['used_counts']} total={out['used_total']} unique={out['used_unique']} not_in_archive={out['used_not_in_archive']}")
    lines.append(f"100-249 train band: {len(out['band_100_249'])} datasets")
    lines.append(f"\nINCLUDED ({len(out['included'])}): never used, 100-249, all 15 exact N=10 partitions succeed")
    for r in out['included']:
        lines.append(f"  {r['ds']} n_train={r['n_train']} C={r['C']} class_counts={r['class_counts']}")
    lines.append(f"\nEXCLUDED from 100-249 band ({len(out['excluded'])}):")
    for r in out['excluded']:
        extra = ''
        if 'failed_partitions' in r:
            extra = ' failed=' + ','.join(f"seed{f['seed']}/{f['dist']}" for f in r['failed_partitions'])
        lines.append(f"  {r['ds']} n_train={r['n_train']} C={r['C']} reason={r['reason']}{extra}")
    lines.append(f"\nexpected (metadata check): {EXPECTED}")
    lines.append(f"re-derived:                      {out['included_names']}")
    lines.append(f"MATCH: {out['match']}")
    txt = '\n'.join(lines)
    open('metadata9_untouched_out.txt', 'w').write(txt + '\n')
    print(txt)
    if not out['match']:
        print('DISCREPANCY: STOP', file=sys.stderr); sys.exit(2)

if __name__ == '__main__':
    main()
