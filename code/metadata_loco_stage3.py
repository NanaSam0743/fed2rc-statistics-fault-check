"""Labels/metadata-only untouched pool for LOCO Stage 3. No features/test/outcomes."""
import zipfile, os, json, collections, sys
import numpy as np, run4 as R4, run6 as R6, run9_joint as R9
from common import DS, BASE
from metadata9_untouched import train_labels

def main():
    z = zipfile.ZipFile(os.path.join(BASE, 'ucr.zip'))
    names = sorted({n.split('/')[0] for n in z.namelist() if n.endswith('_TRAIN.ts')})
    used = {'large12': list(DS), 'development24': list(R4.DS2),
            'confirmatory21': list(R6.DS_CONF), 'joint15': list(R9.DS9)}
    usedset = set(sum(used.values(), []))
    bands = collections.Counter(); recs = []
    shard=int(sys.argv[1]) if len(sys.argv)>1 else 0; nsh=int(sys.argv[2]) if len(sys.argv)>2 else 1
    rem=[n for n in names if n not in usedset]
    for ri,name in enumerate(rem):
        if ri%nsh!=shard: continue
        y, C = train_labels(z, name); n = len(y)
        band = ('<50' if n < 50 else '50-99' if n < 100 else '100-249' if n < 250
                else '250-399' if n < 400 else '400-999' if n < 1000 else '>=1000')
        bands[band] += 1
        fails = []
        for seed in range(5):
            for dc, (dist, beta) in enumerate([('iid', None), ('noniid', .5), ('severe', .1)]):
                try:
                    R4.partition(y, 10, beta, np.random.default_rng(5000 + seed * 10 + dc), 5)
                except RuntimeError:
                    fails.append(f'{seed}/{dist}')
        recs.append(dict(ds=name, n_train=int(n), C=int(C), band=band,
                         class_counts=np.bincount(y).astype(int).tolist(),
                         failed_partitions=fails, qualifies=not fails))
    q = [r for r in recs if r['qualifies']]
    out = dict(archive_total=len(names), used_counts={k: len(v) for k, v in used.items()},
               used_unique=len(usedset), remaining=len(recs), remaining_bands=dict(bands),
               qualifies=q, excluded=[r for r in recs if not r['qualifies']])
    json.dump(out, open(f'metadata_loco_stage3_pool_shard{shard}.json', 'w'), indent=1)
    print('archive', len(names), 'used', out['used_counts'], 'unique', len(usedset), 'remaining', len(recs))
    print('remaining bands', dict(bands))
    print('qualify all 15 partitions:', len(q))
    for r in q: print(r['ds'], r['n_train'], r['C'], r['band'], r['class_counts'])
    print('excluded partition-fail:', len(recs) - len(q))

if __name__ == '__main__':
    main()
