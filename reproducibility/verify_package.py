#!/usr/bin/env python3
"""Verify Fed2RC reproducibility package. Stdlib only.
Checks: (1) every manifest file exists + sha256 matches; (2) every manifest
*.json parses as single JSON (known exception reported, not hidden);
(3) headline numbers in result files match TRACEABILITY values (manifest
headline_checks); (4) trusted-source pilot aggregates recomputed from raw
rows; (5) integration failure-injection count = 7.
Exit nonzero on any mismatch. Run from anywhere:
  python3 verify_package.py [--goal <goal-workspace-path>]
"""
import argparse, hashlib, json, os, statistics, sys

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--goal', default=os.path.expanduser(
        '~/workspace/goals/autonomous-research-gap-and-experiment-cycle'))
    a = ap.parse_args()
    pkg = os.path.dirname(os.path.abspath(__file__))
    man = json.load(open(os.path.join(pkg, 'manifest.json')))
    fails, warns = [], []

    files = [f for s in man['studies'] for f in s['files']] + man['shared_dependencies']
    for f in files:
        p = os.path.join(a.goal, f['path'])
        if not os.path.isfile(p):
            fails.append(f"MISSING {f['path']}"); continue
        if sha(p) != f['sha256']:
            fails.append(f"HASH MISMATCH {f['path']}")
        if f['path'].endswith('.json'):
            try:
                json.load(open(p))
            except Exception as e:
                warns.append(f"JSON PARSE FAIL {f['path']}: {e}")
    print(f"files checked: {len(files)}  hash/missing fails: "
          f"{sum(1 for x in fails)}  json-parse warnings: {len(warns)}")
    for w in warns: print("  WARN", w)

    cache = {}
    def load(rel):
        if rel not in cache:
            cache[rel] = json.load(open(os.path.join(a.goal, rel)))
        return cache[rel]
    n_ok = 0
    for c in man['headline_checks']:
        try:
            v = load(c['file'])
            for seg in c['json_path']:
                v = v[seg]
        except Exception as e:
            fails.append(f"CHECK UNREADABLE {c['label']}: {e}"); continue
        if abs(float(v) - c['expected']) <= c['tol']:
            n_ok += 1
        else:
            fails.append(f"CHECK MISMATCH {c['label']}: got {v}, expected "
                         f"{c['expected']} +- {c['tol']}")
    print(f"headline checks: {n_ok}/{len(man['headline_checks'])} pass")

    # trusted-source pilot: aggregates recomputed from raw rows (no analyze.py exists)
    expect = {'pilot_result.json': dict(material=301, replay=288, honest_rej=0,
                                        honest_n=384, sac_damage=4.15, pbss_damage=0.43),
              'pilot_v2_result.json': dict(material=279, replay=288, honest_rej=0,
                                           honest_n=384, sac_damage=0.000, pbss_damage=0.971)}
    for fn, exp in expect.items():
        rows = load(f"studies/trusted_source_pilot_20261228/{fn}")['rows']
        mat = rej = 0
        for fam in ['a_label_flip_forge', 'b_record_substitute_forge',
                    'd_count_inflate_mix', 'f_omission_subset']:
            for r in rows:
                at = r['attacks'][fam]
                for cid, acc in at['sac_accept'].items():
                    if at.get('material', {}).get(cid, True):
                        mat += 1; rej += (not acc)
        replay = 0
        for fam in ['c1_replay_other_client', 'c2_replay_other_dataset']:
            for r in rows:
                replay += sum(1 for acc in r['attacks'][fam]['sac_accept'].values() if not acc)
        for r in rows:
            replay += sum(1 for v in r['attacks']['g_duplicate_resubmit']['per_client'].values()
                          if v['first_accept'] and not v['second_accept'])
        hrej = hn = 0
        for r in rows:
            for i, x in enumerate(r['honest']['reasons']):
                if i not in r['mal']:
                    hn += 1; hrej += (x != 'ok')
        sac_d = 100 * statistics.mean(r['honest']['acc'] -
                 r['attacks']['a_label_flip_forge']['sac_acc'] for r in rows)
        pbss_d = 100 * statistics.mean(r['honest']['acc'] -
                  r['attacks']['a_label_flip_forge']['pbss_alone_acc'] for r in rows)
        got = dict(material=mat, replay=replay, honest_rej=hrej, honest_n=hn,
                   sac_damage=round(sac_d, 3), pbss_damage=round(pbss_d, 3))
        ok = (rej == mat == exp['material'] and replay == exp['replay'] and
              hrej == exp['honest_rej'] and hn == exp['honest_n'] and
              abs(sac_d - exp['sac_damage']) <= 0.005 and
              abs(pbss_d - exp['pbss_damage']) <= 0.005)
        print(f"trusted {fn}: recomputed {got} rejected={rej} -> {'PASS' if ok else 'FAIL'}")
        if not ok: fails.append(f"TRUSTED RECOMPUTE MISMATCH {fn}: {got} vs {exp}")

    fi = load("studies/pbss_integration_20261228/integration_result.json")[
        'synthetic']['failure_injection']
    refused = sum(1 for v in fi.values() if v.get('refused'))
    print(f"integration failure injection: {refused}/{len(fi)} refused")
    if not (refused == len(fi) == 7):
        fails.append("FAILURE INJECTION COUNT != 7/7")

    if fails:
        print("\nFAILURES:")
        for x in fails: print(" ", x)
        return 1
    print("\nALL CHECKS PASS" + (" (with warnings above)" if warns else ""))
    return 0

if __name__ == '__main__':
    sys.exit(main())
