import json,glob,numpy as np,collections
def load(p): return sum([json.load(open(f)) for f in sorted(glob.glob(p))],[])
R=load('results8_joint_shard*.json'); J=load('joint_clients_shard*.json')
H=load('joint_honest_shard*.json'); tol=json.load(open('joint_tolerances_locked.json'))
print('tol',tol); print('rows',len(R),'joint client rows',len(J),'honest',len(H),'datasets',len(set(r['ds'] for r in R)))
def mean(rows,k='acc'): return 100*np.mean([r[k] for r in rows]) if rows else float('nan')
def sel(m,conds,dists=('iid','noniid')):
    return [r for r in R if r['method']==m and r['cond'] in conds and r['dist'] in dists]
def boot(a,b,conds,dists=('iid','noniid'),k='acc'):
    dif=[]
    for d in sorted(set(r['ds'] for r in R)):
        x=[r for r in sel(a,conds,dists) if r['ds']==d]; y=[r for r in sel(b,conds,dists) if r['ds']==d]
        if x and y: dif.append(mean(x,k)-mean(y,k))
    dif=np.array(dif); rng=np.random.default_rng(0); bs=[rng.choice(dif,len(dif)).mean() for _ in range(5000)]
    return f"{dif.mean():+.2f} [{np.percentile(bs,2.5):+.2f},{np.percentile(bs,97.5):+.2f}] wins {(dif>1e-9).sum()}/{len(dif)} ties {(np.abs(dif)<1e-9).sum()} losses {(dif<-1e-9).sum()}"
# split identity vs results6 dev
R6=[r for r in load('results6_shard*.json') if r['set']=='dev']
key=lambda r:(r['ds'],r['seed'],r['dist'],r['cond'],r['frac'],r['method'])
m6={key(r):r for r in R6}; diffs=[]; wdiffs=[]
for r in R:
    if key(r) in m6:
        diffs.append((abs(r['acc']-m6[key(r)]['acc']),abs(r['f1']-m6[key(r)]['f1']),key(r)))
        wdiffs.append(max(abs(np.array(r['weights'])-np.array(m6[key(r)]['weights']))))
print(f"split identity: {len(diffs)} overlapping cells vs results6 dev, max acc diff {max(d[0] for d in diffs)}, max f1 diff {max(d[1] for d in diffs)}, max weight diff {max(wdiffs)}")
conds_iid=['honest','scale','gaussian','labelflip','partial50','stealth25','selfreported','boundary_eff','A_rank1','A_anti','psd_smart','combined_smart']
for dist in ['iid','noniid','severe']:
    print('\n====',dist,'acc/f1')
    for c in conds_iid:
        if not sel('exact',[c],(dist,)): continue
        print(c,' '.join(f"{m}={mean(sel(m,[c],(dist,))):.2f}/{mean(sel(m,[c],(dist,)),'f1'):.2f}" for m in ['exact','combined','combined_joint','oracle']),
              '| joint-current',boot('combined_joint','combined',[c],(dist,)) if c!='honest' else '',
              '| joint-oracle',boot('combined_joint','oracle',[c],(dist,)) if c!='honest' else '')
print('\n==== aggregates')
for name,conds,dists in [('in-assumption five',['scale','gaussian','labelflip','partial50','stealth25'],('iid','noniid')),
    ('frozen six (+selfreported diagnostic)',['scale','gaussian','labelflip','partial50','stealth25','selfreported'],('iid','noniid')),
    ('boundary',['boundary_eff'],('iid','noniid')),('boundary severe',['boundary_eff'],('severe',)),
    ('A_rank1',['A_rank1'],('iid','noniid')),('A_rank1 severe',['A_rank1'],('severe',)),
    ('A_anti',['A_anti'],('iid','noniid')),('psd_smart',['psd_smart'],('iid','noniid')),
    ('psd_smart severe',['psd_smart'],('severe',)),('combined_smart',['combined_smart'],('iid','noniid')),
    ('combined_smart severe',['combined_smart'],('severe',))]:
    print(name,' '.join(f"{m}={mean(sel(m,conds,dists)):.2f}/{mean(sel(m,conds,dists),'f1'):.2f}" for m in ['exact','combined','combined_joint','oracle']),
          '| joint-current acc',boot('combined_joint','combined',conds,dists),'f1',boot('combined_joint','combined',conds,dists,'f1'),
          '| joint-oracle',boot('combined_joint','oracle',conds,dists))
print('\n==== honest cost/flags')
for dist in ['iid','noniid','severe']:
    e=mean(sel('exact',['honest'],(dist,)))
    for m in ['combined','combined_joint']:
        rr=sel(m,['honest'],(dist,)); w=np.array([x for r in rr for x in r['weights']])
        print(dist,m,f"acc={mean(rr):.2f} f1={mean(rr,'f1'):.2f} cost={mean(rr)-e:+.2f} rej%={100*np.mean(w==0):.2f} down%={100*np.mean((w>0)&(w<1)):.2f}",
              dict(collections.Counter(x for r in rr for rs in r['reasons'] for x in rs)))
print('\n==== joint component flags: faulty clients (rates %), honest clients in same splits')
for dist in ['iid','noniid','severe']:
    print('--',dist)
    for c in conds_iid[1:]:
        M=[r for r in J if r['cond']==c and r['dist']==dist and r['mal']]
        if not M: continue
        Hn=[r for r in J if r['cond']==c and r['dist']==dist and not r['mal']]
        comps=['joint_range','joint_slack','joint_Bcount','joint_numerical']
        rho=np.array([r['rho'] for r in M if r['rho'] is not None],float); sl=np.array([r['slack_norm'] for r in M if r['slack_norm'] is not None])
        print(c,f"nmal={len(M)}",' '.join(f"{x[6:]}={100*np.mean([x in r['flags'] for r in M]):.1f}" for x in comps),
              f"any={100*np.mean([bool(r['flags']) for r in M]):.1f} honest_any={100*np.mean([bool(r['flags']) for r in Hn]):.2f}",
              f"rho med={np.median(rho):.4g} min={rho.min():.4g} max={rho.max():.4g} | slack med={np.median(sl):.4g} min={sl.min():.4g} max={sl.max():.4g}",
              f"| rank med={np.median([r['rank'] for r in M]):.0f} range={min(r['rank'] for r in M)}-{max(r['rank'] for r in M)}")
print('\n==== detection (weight 0 %) / mean faulty weight / honest rej%')
for dist in ['iid','noniid','severe']:
    print('--',dist)
    for c in conds_iid[1:]:
        if not sel('combined',[c],(dist,)): continue
        line=c
        for m in ['combined','combined_joint']:
            rr=sel(m,[c],(dist,)); mw=np.array([r['weights'][i] for r in rr for i in r['mal']])
            hw=np.array([r['weights'][i] for r in rr for i in range(10) if i not in r['mal']])
            line+=f" | {m} det={100*np.mean(mw==0):.1f} mw={np.mean(mw):.3f} h0={100*np.mean(hw==0):.2f} hdown={100*np.mean((hw>0)&(hw<1)):.1f}"
        print(line)
        rr=sel('combined_joint',[c],(dist,))
        print('   faulty reasons joint:',dict(collections.Counter(x for r in rr for i in r['mal'] for x in (r['reasons'][i] or []))))
print('\n==== adaptive chosen candidates and joint flags by candidate')
for c in ['psd_smart','combined_smart']:
    for dist in ['iid','noniid','severe']:
        M=[r for r in J if r['cond']==c and r['dist']==dist and r['mal']]
        print(c,dist,'splits chosen',dict(collections.Counter(r['chosen'] for r in M[::2])))
        by=collections.defaultdict(list)
        for r in M: by[r['chosen']].append(r)
        for k,v in sorted(by.items()):
            print(f"   {k}: mal={len(v)} any={100*np.mean([bool(r['flags']) for r in v]):.1f}% range={100*np.mean(['joint_range' in r['flags'] for r in v]):.1f} slack={100*np.mean(['joint_slack' in r['flags'] for r in v]):.1f} Bcount={100*np.mean(['joint_Bcount' in r['flags'] for r in v]):.1f} rho_med={np.median([r['rho'] for r in v]):.4g} slack_med={np.median([r['slack_norm'] for r in v]):.4g}")
print('\n==== per-dataset combined_smart iid+noniid current -> joint (oracle)')
for d in sorted(set(r['ds'] for r in R)):
    f=lambda m: mean([r for r in sel(m,['combined_smart']) if r['ds']==d])
    print(d,f"{f('combined'):.2f} -> {f('combined_joint'):.2f} (oracle {f('oracle'):.2f}, exact {f('exact'):.2f})")
print('\n==== runtime/memory')
ts=np.array([r['t'] for r in J]); th=np.array([r['t'] for r in H])
print(f"joint check per client attacks file (cached honest repeated): mean={ts.mean():.3f} med={np.median(ts):.3f} max={ts.max():.3f}s")
print(f"joint check honest uncached n={len(th)}: mean={th.mean():.3f} med={np.median(th):.3f} p95={np.percentile(th,95):.3f} max={th.max():.3f}s; N=10 arithmetic mean={10*th.mean():.2f}s")
mal_t=np.array([r['t'] for r in J if r['mal']]); print(f"faulty uncached n={len(mal_t)} mean={mal_t.mean():.3f} med={np.median(mal_t):.3f} max={mal_t.max():.3f}s")
for f in sorted(glob.glob('joint_*_times_shard*.json')): print(f,json.load(open(f)))
print('numerical failures honest',sum(bool(r.get('numerical')) for r in H),'attacks mal',sum(bool(r.get('numerical')) for r in J if r['mal']))
print('honest ranks: rank<n',sum(r['rank']<r['n'] for r in H),'=n',sum(r['rank']==r['n'] for r in H),'>n',sum(r['rank']>r['n'] for r in H),'of',len(H))
