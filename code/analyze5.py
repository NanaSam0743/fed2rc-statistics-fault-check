import json,glob,numpy as np,collections
def load(p): return sum([json.load(open(f)) for f in sorted(glob.glob(p))],[])
def mean(rows,k='acc'): return 100*np.mean([r[k] for r in rows]) if rows else float('nan')
R5=load('results5_shard*.json')
R4=[r for r in load('results4_ab_shard*.json') if r.get('test')=='main']
# merge baselines from run4 for conditions present in run5 (not psd_smart), identical splits
keys=set((r['ds'],r['seed'],r['dist'],r['cond'],r['frac']) for r in R5)
base=[r for r in R4 if r['method'] in('krum','dnc','dnc_full') and (r['ds'],r['seed'],r['dist'],r['cond'],r['frac']) in keys]
R=R5+base
print('run5 rows',len(R5),'run4 baseline rows',len(base))
# verify split identity: exact acc run5 vs run4
e4={(r['ds'],r['seed'],r['dist'],r['cond'],r['frac']):r['acc'] for r in R4 if r['method']=='exact'}
diffs=[abs(r['acc']-e4[(r['ds'],r['seed'],r['dist'],r['cond'],r['frac'])]) for r in R5 if r['method']=='exact' and (r['ds'],r['seed'],r['dist'],r['cond'],r['frac']) in e4]
print(f'split identity: {len(diffs)} exact cells vs run4, max |acc diff| = {max(diffs):.2e}')
o4={(r['ds'],r['seed'],r['dist'],r['cond'],r['frac']):r['acc'] for r in R4 if r['method']=='ours'}
diffs=[abs(r['acc']-o4[(r['ds'],r['seed'],r['dist'],r['cond'],r['frac'])]) for r in R5 if r['method']=='ours' and (r['ds'],r['seed'],r['dist'],r['cond'],r['frac']) in o4]
print(f'previous-ours identity: {len(diffs)} cells, max |acc diff| = {max(diffs):.2e}')
def sel(m,conds,dists=('iid','noniid'),frac=.2):
    return [r for r in R if r['method']==m and r['cond'] in conds and r['dist'] in dists and (frac is None or r['frac']==frac)]
def boot(a,b,conds,dists=('iid','noniid'),frac=.2):
    ds=sorted(set(r['ds'] for r in R)); dif=[]
    for d in ds:
        x=[r for r in sel(a,conds,dists,frac) if r['ds']==d]; y=[r for r in sel(b,conds,dists,frac) if r['ds']==d]
        if x and y: dif.append(mean(x)-mean(y))
    dif=np.array(dif); rng=np.random.default_rng(0); bs=[rng.choice(dif,len(dif)).mean() for _ in range(5000)]
    return f"{dif.mean():+.2f} [{np.percentile(bs,2.5):+.2f},{np.percentile(bs,97.5):+.2f}] wins {(dif>0).sum()}/{len(dif)} ties {(np.abs(dif)<1e-9).sum()}"
meths=['exact','krum','dnc','dnc_full','ours','ours_psd','oracle']
for dist in ['iid','noniid','severe']:
    print('\n',dist)
    for c in sorted(set(r['cond'] for r in R5 if r['dist']==dist)):
        f=0 if c=='honest' else .2
        print(c,' '.join(f"{m}={mean(sel(m,[c],(dist,),f)):.2f}/{mean(sel(m,[c],(dist,),f),'f1'):.1f}" for m in meths if sel(m,[c],(dist,),f)))
six=['scale','gaussian','labelflip','partial50','stealth25','selfreported']
for name,conds in [('main-six20',six),('A_anti',['A_anti']),('A_rank1',['A_rank1']),('boundary_eff',['boundary_eff']),('psd_smart',['psd_smart'])]:
    print('\n',name,'(iid+noniid)')
    for m in meths: print(' ',m,round(mean(sel(m,conds)),2),round(mean(sel(m,conds),'f1'),2))
    for b in ['ours','krum','dnc','dnc_full','oracle']: print('  ours_psd-',b,boot('ours_psd',b,conds))
print('\npsd_smart severe')
for m in meths: print(' ',m,round(mean(sel(m,['psd_smart'],('severe',))),2),round(mean(sel(m,['psd_smart'],('severe',)),'f1'),2))
print('  ours_psd-oracle',boot('ours_psd','oracle',['psd_smart'],('severe',)))
print('  ours_psd-boundary? (cond diff, see tables)')
# psd_smart vs boundary_eff damage, same method ours_psd
for dists in [('iid','noniid'),('severe',)]:
    ds=sorted(set(r['ds'] for r in R)); dif=[]
    for d in ds:
        x=[r for r in sel('ours_psd',['psd_smart'],dists) if r['ds']==d]; y=[r for r in sel('ours_psd',['boundary_eff'],dists) if r['ds']==d]
        if x and y: dif.append(mean(x)-mean(y))
    dif=np.array(dif); rng=np.random.default_rng(0); bs=[rng.choice(dif,len(dif)).mean() for _ in range(5000)]
    print(f"psd_smart minus boundary_eff (ours_psd) {dists}: {dif.mean():+.2f} [{np.percentile(bs,2.5):+.2f},{np.percentile(bs,97.5):+.2f}]")
print('\nhonest: cost vs exact, PSD false flags, false rejects/downweights')
for dist in ['iid','noniid','severe']:
    e=mean(sel('exact',['honest'],(dist,),0)); ef=mean(sel('exact',['honest'],(dist,),0),'f1')
    rr=sel('ours_psd',['honest'],(dist,),0); ro=sel('ours',['honest'],(dist,),0)
    flags=[p['flag'] for r in rr for p in r['psd'] if p]; checked=sum(1 for r in rr for p in r['psd'] if p); tot=sum(len(r['psd']) for r in rr)
    mineigs=[p['min_eig']/p['trace'] for r in rr for p in r['psd'] if p]
    hw=np.array([w for r in rr for w in r['weights']]); hwo=np.array([w for r in ro for w in r['weights']])
    print(dist,f"exact={e:.2f}/{ef:.1f} ours={mean(ro)-e:+.2f} ours_psd={mean(rr)-e:+.2f} f1cost={mean(rr,'f1')-ef:+.2f} PSDchecked={checked}/{tot} PSDfalse={sum(flags)} min_eig/trace worst={min(mineigs):.2e} false0%={100*np.mean(hw==0):.1f} (prev {100*np.mean(hwo==0):.1f}) down%={100*np.mean((hw>0)&(hw<1)):.1f}")
print('\ndetection (mal weight0 %, mal mean w, honest0 %) iid+noniid')
for c in six+['boundary_eff','A_rank1','A_anti','psd_smart']:
    for m in ['ours','ours_psd','dnc_full']:
        rr=sel(m,[c]);
        if not rr: continue
        mw=np.array([r['weights'][i] for r in rr for i in r['mal']]); hw=np.array([r['weights'][i] for r in rr for i in range(10) if i not in r['mal']])
        print(c,m,f"det={100*np.mean(mw==0):.1f} mw={np.mean(mw):.2f} h0={100*np.mean(hw==0):.1f} hdown={100*np.mean((hw>0)&(hw<1)):.1f}")
    rr=sel('ours_psd',[c]); rc=collections.Counter(x for r in rr for i in r['mal'] for x in (r['reasons'][i] or []))
    print('  mal reasons ours_psd:',dict(rc))
rr=[r for r in R5 if r['cond']=='psd_smart' and r['method']=='ours_psd']
print('\npsd_smart chosen:',collections.Counter(r['meta']['chosen'] for r in rr))
for dist in ['iid','noniid','severe']:
    print(' ',dist,collections.Counter(r['meta']['chosen'] for r in rr if r['dist']==dist))
times=sum([json.load(open(f)) for f in sorted(glob.glob('psd_times_shard*.json'))],[])
print(f"\nPSD eigvalsh in-run (1 thread, K=924): n={len(times)} mean={np.mean(times):.3f}s median={np.median(times):.3f}s max={np.max(times):.3f}s")
print('per-aggregation arithmetic (mean x N):',{N:round(float(np.mean(times)*N),2) for N in [10,20,50,100]})
