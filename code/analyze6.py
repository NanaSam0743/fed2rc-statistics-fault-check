import json,glob,numpy as np,collections
def load(p): return sum([json.load(open(f)) for f in sorted(glob.glob(p))],[])
R=load('results6_shard*.json')
def mean(rows,k='acc'): return 100*np.mean([r[k] for r in rows]) if rows else float('nan')
print('rows',len(R),'datasets',collections.Counter((r['set'],r['ds']) for r in R).__len__())
for s in ['dev','conf']: print(s,sorted(set(r['ds'] for r in R if r['set']==s)))
def sel(s,m,conds,dists=('iid','noniid'),frac=.2):
    return [r for r in R if r['set']==s and r['method']==m and r['cond'] in conds and r['dist'] in dists and (frac is None or r['frac']==frac)]
def boot(s,a,b,conds,dists=('iid','noniid'),frac=.2):
    ds=sorted(set(r['ds'] for r in R if r['set']==s)); dif=[]
    for d in ds:
        x=[r for r in sel(s,a,conds,dists,frac) if r['ds']==d]; y=[r for r in sel(s,b,conds,dists,frac) if r['ds']==d]
        if x and y: dif.append(mean(x)-mean(y))
    dif=np.array(dif); rng=np.random.default_rng(0); bs=[rng.choice(dif,len(dif)).mean() for _ in range(5000)]
    return f"{dif.mean():+.2f} [{np.percentile(bs,2.5):+.2f},{np.percentile(bs,97.5):+.2f}] wins {(dif>1e-9).sum()}/{len(dif)} ties {(np.abs(dif)<1e-9).sum()}"
meths=['exact','krum','dnc','dnc_full','ours_psd','aside_only','combined','oracle']
six=['scale','gaussian','labelflip','partial50','stealth25','selfreported']
for s in ['dev','conf']:
    print('\n====',s)
    for dist in ['iid','noniid','severe']:
        print('\n',dist)
        for c in sorted(set(r['cond'] for r in R if r['set']==s and r['dist']==dist)):
            f=0 if c=='honest' else .2
            print(c,' '.join(f"{m}={mean(sel(s,m,[c],(dist,),f)):.2f}/{mean(sel(s,m,[c],(dist,),f),'f1'):.1f}" for m in meths if sel(s,m,[c],(dist,),f)))
    for name,conds,dists in [('main-six20',six,('iid','noniid')),('A_anti',['A_anti'],('iid','noniid')),('A_rank1',['A_rank1'],('iid','noniid')),('boundary_eff',['boundary_eff'],('iid','noniid')),('psd_smart',['psd_smart'],('iid','noniid')),('combined_smart',['combined_smart'],('iid','noniid')),('psd_smart severe',['psd_smart'],('severe',)),('combined_smart severe',['combined_smart'],('severe',)),('boundary severe',['boundary_eff'],('severe',))]:
        print('\n',name,dists)
        for m in meths: print(' ',m,round(mean(sel(s,m,conds,dists)),2),round(mean(sel(s,m,conds,dists),'f1'),2))
        for b in ['ours_psd','krum','dnc','dnc_full','oracle']: print('  combined-',b,boot(s,'combined',b,conds,dists))
    print('\nhonest cost/flags')
    for dist in ['iid','noniid','severe']:
        e=mean(sel(s,'exact',['honest'],(dist,),0)); ef=mean(sel(s,'exact',['honest'],(dist,),0),'f1')
        line=f"{dist} exact={e:.2f}/{ef:.2f}"
        for m in ['ours_psd','aside_only','combined','dnc','krum']:
            rr=sel(s,m,['honest'],(dist,),0); hw=np.array([w for r in rr for w in r['weights']])
            line+=f" | {m} cost={mean(rr)-e:+.2f} f1={mean(rr,'f1')-ef:+.2f} rej%={100*np.mean(hw==0):.1f} down%={100*np.mean((hw>0)&(hw<1)):.1f}"
        print(line)
        rr=sel(s,'combined',['honest'],(dist,),0)
        print('  reasons',dict(collections.Counter(x for r in rr for rs in r['reasons'] for x in rs)),'clients',10*len(rr))
    print('\ndetection iid+noniid (det% malw honest0% honestdown%)')
    for c in six+['boundary_eff','A_rank1','A_anti','psd_smart','combined_smart']:
        for m in ['ours_psd','aside_only','combined','dnc_full']:
            rr=sel(s,m,[c])
            mw=np.array([r['weights'][i] for r in rr for i in r['mal']]); hw=np.array([r['weights'][i] for r in rr for i in range(10) if i not in r['mal']])
            print(c,m,f"det={100*np.mean(mw==0):.1f} mw={np.mean(mw):.2f} h0={100*np.mean(hw==0):.1f} hdown={100*np.mean((hw>0)&(hw<1)):.1f}")
        rr=sel(s,'combined',[c]); print('  mal reasons combined:',dict(collections.Counter(x for r in rr for i in r['mal'] for x in (r['reasons'][i] or []))))
    for c in ['psd_smart','combined_smart']:
        rr=[r for r in R if r['set']==s and r['cond']==c and r['method']=='combined']
        print(c,'chosen',collections.Counter(r['meta']['chosen'] for r in rr))
        for dist in ['iid','noniid','severe']: print(' ',dist,collections.Counter(r['meta']['chosen'] for r in rr if r['dist']==dist))
times=[json.load(open(f)) for f in sorted(glob.glob('aside_times_shard*.json'))]
at=sum([t['a_times'] for t in times],[]); pt=sum([t['psd_times'] for t in times],[])
print(f"\nA-check per aggregation (incl attacker simulations): n={len(at)} mean={np.mean(at):.3f}s median={np.median(at):.3f}s max={np.max(at):.3f}s")
print(f"PSD eigvalsh per client: n={len(pt)} mean={np.mean(pt):.3f}s median={np.median(pt):.3f}s")
rr=[r for r in R if r['method']=='combined']
print('combined t_agg mean (B+A, PSD cached separately)',round(float(np.mean([r['t_agg'] for r in rr])),3))
