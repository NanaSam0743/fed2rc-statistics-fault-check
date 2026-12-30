#!/usr/bin/env python3
"""Aggregate rows_merged.json into result.json + printed tables.
Dataset-mean aggregation. Arm-failure cells (aggregation refused,
all-zero weights) are counted and handled by sensitivity imputation,
never silently dropped without trace."""
import json, os
from collections import Counter
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = ['base_joint', 'current', 'indep', 'indep_med', 'oracle']

def ds_mean(rows, conds, arm, dists=None, impute=None):
    """impute: None = completed cells only; 'base_joint'/'current' =
    failed arm cell takes that arm's accuracy in the same cell."""
    per = {}
    for r in rows:
        if r['cond'] not in conds:
            continue
        if dists and r['dist'] not in dists:
            continue
        v = r['acc'].get(arm)
        if v is None and impute:
            v = r['acc'].get(impute)
        if v is None:
            continue
        per.setdefault(r['ds'], []).append(v * 100)
    if not per:
        return None, {}, 0
    per_ds = {d: float(np.mean(v)) for d, v in sorted(per.items())}
    return float(np.mean(list(per_ds.values()))), per_ds, sum(len(v) for v in per.values())

def main():
    rows = json.load(open(os.path.join(HERE, 'rows_merged.json')))
    out = dict(n_rows=len(rows),
               sources=dict(Counter(r['source'] for r in rows)),
               # CPU ledger (see REPORT.md): pre-panel smoke/unit/debug
               # ~230; panel shards 0/1 exact, shards 2/3 log cpu at last
               # completed cell + up to one joint construction each lost
               # to restart; rerun of 2 missing cells measured.
               cpu_ledger=dict(pre_panel_approx=230,
                               shard0=881.9, shard1=876.8,
                               shard2_last_logged=880, shard3_last_logged=864,
                               lost_construction_upper_each=55))
    rerun_p = os.path.join(HERE, 'result_rerun_missing.json')
    if os.path.exists(rerun_p):
        out['cpu_ledger']['rerun_missing'] = json.load(open(rerun_p))['cpu_s']
    led = out['cpu_ledger']
    out['cpu_total_upper_approx'] = (led['pre_panel_approx'] + led['shard0']
        + led['shard1'] + led['shard2_last_logged'] + led['shard3_last_logged']
        + 2 * led['lost_construction_upper_each']
        + led.get('rerun_missing', 0))
    print('rows', len(rows), out['sources'])
    print('cpu total upper approx', round(out['cpu_total_upper_approx']))
    # arm failures
    fails = Counter()
    fail_cells = []
    for r in rows:
        for arm in ARMS:
            if r['acc'].get(arm) is None:
                fails[(r['cond'], arm)] += 1
                fail_cells.append(dict(ds=r['ds'], seed=r['seed'],
                                       dist=r['dist'], cond=r['cond'], arm=arm))
    out['arm_failures'] = {f"{c}/{a}": n for (c, a), n in sorted(fails.items())}
    out['arm_failure_cells'] = fail_cells
    print('arm failures', out['arm_failures'])
    groups = {
        'honest': (['honest'], None),
        'labelflip': (['labelflip'], None),
        'joint_smart': (['joint_smart'], None),
        'attack_pooled': (['labelflip', 'joint_smart'], None),
        'attack_iid': (['labelflip', 'joint_smart'], ['iid']),
        'attack_noniid': (['labelflip', 'joint_smart'], ['noniid']),
        'honest_iid': (['honest'], ['iid']),
        'honest_noniid': (['honest'], ['noniid']),
    }
    summary = {}
    for g, (conds, dists) in groups.items():
        summary[g] = {}
        print(f"\n{g}:")
        for arm in ARMS:
            m, per, n = ds_mean(rows, conds, arm, dists)
            mf, _, nf = ds_mean(rows, conds, arm, dists, impute='base_joint')
            summary[g][arm] = dict(mean_completed=m, per_ds=per, n_cells=n,
                                   mean_basejoint_fallback=mf, n_cells_fallback=nf)
            print(f"  {arm:12s} completed {m:.2f} (n={n})  fallback {mf:.2f} (n={nf})"
                  if m is not None else f"  {arm:12s}  -")
        for tag, key in [('completed', 'mean_completed'),
                         ('fallback', 'mean_basejoint_fallback')]:
            d = summary[g]['indep'][key] - summary[g]['current'][key]
            dm = summary[g]['indep_med'][key] - summary[g]['current'][key]
            summary[g][f'delta_indep_minus_current_{tag}'] = d
            summary[g][f'delta_indep_med_minus_current_{tag}'] = dm
            print(f"  Delta[{tag}] indep-current {d:+.2f}pp  indep_med-current {dm:+.2f}pp")
    out['summary'] = summary
    for g in ('attack_pooled', 'honest'):
        print(f"\nper-dataset {g} (completed) indep-current pp:")
        for ds in summary[g]['current']['per_ds']:
            cur = summary[g]['current']['per_ds'][ds]
            ind = summary[g]['indep']['per_ds'].get(ds)
            print(f"  {ds:28s} current {cur:.2f} indep "
                  f"{ind:.2f} delta {ind-cur:+.2f}" if ind is not None
                  else f"  {ds:28s} current {cur:.2f} indep -")
    # weight stats: only rows with full weights saved
    wrows = [r for r in rows if 'weights' in r]
    out['n_rows_with_weights'] = len(wrows)
    wstats = {}
    for cond in ('honest', 'labelflip', 'joint_smart'):
        wstats[cond] = {}
        for arm in ('base_joint', 'current', 'indep', 'indep_med'):
            mal_w, hon_w = [], []
            for r in wrows:
                if r['cond'] != cond:
                    continue
                for i, w in enumerate(r['weights'][arm]):
                    (mal_w if i in r['mal'] else hon_w).append(w)
            wstats[cond][arm] = dict(
                mal_mean=float(np.mean(mal_w)) if mal_w else None,
                mal_zero_rate=float(np.mean([w == 0 for w in mal_w])) if mal_w else None,
                hon_mean=float(np.mean(hon_w)) if hon_w else None,
                hon_down_rate=float(np.mean([w < 1 for w in hon_w])) if hon_w else None,
                hon_zero_rate=float(np.mean([w == 0 for w in hon_w])) if hon_w else None,
                n_mal=len(mal_w), n_hon=len(hon_w))
            s = wstats[cond][arm]
            print(f"{cond:12s} {arm:12s} mal_w "
                  f"{'-' if s['mal_mean'] is None else round(s['mal_mean'],3)} "
                  f"hon_w {round(s['hon_mean'],3)} hon_down {s['hon_down_rate']:.3f} "
                  f"hon_zero {s['hon_zero_rate']:.3f} (cells {s['n_hon']//10})")
    out['weight_stats'] = wstats
    out['mirror_full_w_maxdiff'] = max(r['mirror_full_w_maxdiff'] for r in wrows)
    diffs = [r['current_excess_recompute_maxdiff'] for r in wrows
             if r.get('current_excess_recompute_maxdiff') is not None]
    out['current_excess_recompute_maxdiff'] = max(diffs) if diffs else None
    out['t_current_cpu_mean'] = float(np.mean([r['t_current_cpu'] for r in wrows]))
    out['t_indep_cpu_mean'] = float(np.mean([r['t_indep_cpu'] for r in wrows]))
    print('\nmirror maxdiff', out['mirror_full_w_maxdiff'],
          'excess recompute maxdiff', out['current_excess_recompute_maxdiff'])
    print('mean cpu current defence', round(out['t_current_cpu_mean'], 2),
          'indep arm', round(out['t_indep_cpu_mean'], 2),
          'weight rows', len(wrows))
    flips = Counter()
    for r in wrows:
        for i in range(10):
            a, b = r['current_act'][i], r['indep_act'][i]
            if a != b:
                flips[(str(a), str(b))] += 1
    out['action_flips'] = {f"{a} -> {b}": n for (a, b), n in sorted(flips.items())}
    print('action flips', out['action_flips'])
    # verdict: preregistered thresholds on both completed and
    # base_joint-fallback deltas; agree => that verdict, else ambiguous
    def verdict(da, dh):
        if da >= 0.30 and dh >= -0.30:
            return 'adopt-worthy'
        if da <= -0.30 or dh <= -0.50:
            return 'harmful'
        return 'neutral'
    vc = verdict(summary['attack_pooled']['delta_indep_minus_current_completed'],
                 summary['honest']['delta_indep_minus_current_completed'])
    vf = verdict(summary['attack_pooled']['delta_indep_minus_current_fallback'],
                 summary['honest']['delta_indep_minus_current_fallback'])
    out['verdict_completed'] = vc
    out['verdict_fallback'] = vf
    out['verdict'] = vc if vc == vf else f'ambiguous ({vc} completed / {vf} fallback)'
    print(f"\nverdict completed={vc} fallback={vf} -> {out['verdict']}")
    json.dump(out, open(os.path.join(HERE, 'result.json'), 'w'), indent=1)
    print('wrote result.json')

if __name__ == '__main__':
    main()
