import json,glob,numpy as np,collections,csv,os
def load(p): return sum([json.load(open(f)) for f in sorted(glob.glob(p))],[])
M=load('results7_main_shard*.json'); S=load('results7_scale_shard*.json'); R6=load('results6_shard*.json')
def mean(rows,k='acc'): return 100*float(np.mean([r[k] for r in rows])) if rows else float('nan')
def sel(R,m=None,conds=None,dists=None,frac=None,N=None,ps=None):
    return [r for r in R if (m is None or r['method']==m) and (conds is None or r['cond'] in conds) and (dists is None or r['dist'] in dists)
            and (frac is None or r['frac']==frac) and (N is None or r['N']==N) and (ps is None or r.get('pass_')==ps)]
def boot(R,a,b,conds,dists,frac=None,N=None,k='acc'):
    ds=sorted(set(r['ds'] for r in sel(R,a,conds,dists,frac,N))); dif=[]
    for d in ds:
        x=[r for r in sel(R,a,conds,dists,frac,N) if r['ds']==d]; y=[r for r in sel(R,b,conds,dists,frac,N) if r['ds']==d]
        if x and y: dif.append(mean(x,k)-mean(y,k))
    dif=np.array(dif); rng=np.random.default_rng(0); bs=[rng.choice(dif,len(dif)).mean() for _ in range(5000)]
    return f"{dif.mean():+.2f} [{np.percentile(bs,2.5):+.2f},{np.percentile(bs,97.5):+.2f}] wins {(dif>1e-9).sum()}/{len(dif)} ties {(np.abs(dif)<=1e-9).sum()}"
def flags(rows,who='mal'):
    ws=[]; reasons=collections.Counter()
    for r in rows:
        idx=r['mal'] if who=='mal' else [i for i in range(r['N']) if i not in r['mal']]
        for i in idx:
            ws.append(r['weights'][i])
            if r.get('reasons'): reasons.update(r['reasons'][i] or [])
    ws=np.array(ws,float)
    return f"n={len(ws)} rej%={100*np.mean(ws==0):.1f} down%={100*np.mean((ws>0)&(ws<1)):.1f} meanw={np.mean(ws):.3f} reasons={dict(reasons)}" if len(ws) else 'none'
print('rows main',len(M),'scale',len(S))
print('main datasets',sorted(set(r['ds'] for r in M)),'\nscale',sorted(set(r['ds'] for r in S)))
# split identity vs results6
key=lambda r:(r['ds'],r['seed'],r['dist'],r['cond'],r['frac'],r['method'])
old={key(r):r for r in R6 if r['set']=='conf'}
diffs=[]; n=0
for r in M:
    if r['method'] in('exact','combined') and key(r) in old:
        diffs.append(abs(r['acc']-old[key(r)]['acc'])); n+=1
print(f"\nSPLIT IDENTITY overlapping exact/combined cells={n} max acc diff={max(diffs) if diffs else None}")
METH=['exact','clipping','normalisation','coord_median','trimmed_mean','geomed','krum','dnc','dnc_full','combined','oracle']
six=['scale','gaussian','labelflip','partial50','stealth25','selfreported']
print("\n== EXP1 count inflation (20%) and selfreported, by dist ==")
for dist in ['iid','noniid','severe']:
    print(dist,'honest exact',round(mean(sel(M,'exact',['honest'],(dist,),0)),2),round(mean(sel(M,'exact',['honest'],(dist,),0),'f1'),2),
          'combined',round(mean(sel(M,'combined',['honest'],(dist,),0)),2))
    for c in ['count_x5','selfreported']:
        print(' ',c,' '.join(f"{m}={mean(sel(M,m,[c],(dist,),.2)):.2f}/{mean(sel(M,m,[c],(dist,),.2),'f1'):.2f}" for m in METH))
        print('   final mal',flags(sel(M,'combined',[c],(dist,),.2)),'| honest-in-cond',flags(sel(M,'combined',[c],(dist,),.2),'honest'))
        print('   combined-oracle',boot(M,'combined','oracle',[c],(dist,),.2),'combined-exact',boot(M,'combined','exact',[c],(dist,),.2))
# weights identity count_x5 vs honest
hw={(r['ds'],r['seed'],r['dist']):r['weights'] for r in sel(M,'combined',['honest'],None,0)}
md=max(float(np.max(np.abs(np.array(r['weights'])-np.array(hw[(r['ds'],r['seed'],r['dist'])])))) for r in sel(M,'combined',['count_x5'],None,.2))
print('count_x5 final weights vs honest-split weights: max abs diff',md)
print("\n== EXP2a ratios N=10 ==")
for dist in ['iid','noniid','severe']:
    print(dist,'honest exact/combined',round(mean(sel(M,'exact',['honest'],(dist,),0)),2),round(mean(sel(M,'combined',['honest'],(dist,),0)),2))
    for c in ['labelflip','A_rank1']:
        for f in [.1,.2,.3,.4]:
            rr=sel(M,'combined',[c],(dist,),f)
            print(f" {c} {f}: "+' '.join(f"{m}={mean(sel(M,m,[c],(dist,),f)):.2f}/{mean(sel(M,m,[c],(dist,),f),'f1'):.1f}" for m in ['exact','krum','dnc','dnc_full','combined','oracle']),
                  '| final mal',flags(rr),'| comb-oracle',boot(M,'combined','oracle',[c],(dist,),f),'comb-dnc_full',boot(M,'combined','dnc_full',[c],(dist,),f))
print("\n== EXP2b scale ==")
splits=load('splits7_scale_shard*.json')+load('splits7_main_shard*.json')
for N in [10,20,50,100]:
    sp=[s for s in splits if s['N']==N]
    if sp:
        sz=np.array([x for s in sp for x in s['sizes']])
        print(f"N={N} datasets={len(set(s['ds'] for s in sp))} splits={len(sp)} client size min={sz.min()} median={np.median(sz):.0f} mean={sz.mean():.1f} max={sz.max()}")
        for dist in sorted(set(s['dist'] for s in sp)):
            sz=np.array([x for s in sp if s['dist']==dist for x in s['sizes']]); print(f"  {dist} min={sz.min()} med={np.median(sz):.0f} max={sz.max()}")
for N in [20,50,100]:
    for dist in ['iid','noniid']:
        print(f"\nN={N} {dist} datasets={sorted(set(r['ds'] for r in S if r['N']==N))}")
        for c,f in [('honest',0),('labelflip',.2),('A_rank1',.2),('scale',.2)]:
            rr=sel(S,'combined',[c],(dist,),f,N)
            if not rr: continue
            print(f" {c}: "+' '.join(f"{m}={mean(sel(S,m,[c],(dist,),f,N)):.2f}/{mean(sel(S,m,[c],(dist,),f,N),'f1'):.1f}" for m in ['exact','krum','dnc','dnc_full','combined','oracle']),
                  '| final',flags(rr,'mal' if f else 'honest'),'| comb-oracle',boot(S,'combined','oracle',[c],(dist,),f,N) if f else boot(S,'combined','exact',[c],(dist,),f,N),
                  'comb-dnc',boot(S,'combined','dnc',[c],(dist,),f,N))
print("\n== EXP3 extra baselines, confirmatory IID+nonIID 20% ==")
for name,conds,f in [('honest',['honest'],0),('main_six',six,.2)]+[(c,[c],.2) for c in six+['count_x5','A_rank1','combined_smart']]:
    print(name,' '.join(f"{m}={mean(sel(M,m,conds,('iid','noniid'),f)):.2f}/{mean(sel(M,m,conds,('iid','noniid'),f),'f1'):.2f}" for m in METH))
for b in ['clipping','normalisation','coord_median','trimmed_mean','geomed']:
    print('main-six combined-',b,boot(M,'combined',b,six,('iid','noniid'),.2),'| honest cost',b,boot(M,b,'exact',['honest'],('iid','noniid'),0),
          '| combined_smart combined-',b,boot(M,'combined',b,['combined_smart'],('iid','noniid'),.2))
print('honest by dist extra:')
for dist in ['iid','noniid','severe']:
    print(dist,' '.join(f"{m}={mean(sel(M,m,['honest'],(dist,),0)):.2f}" for m in METH))
print("\n== EXP4 shift ==")
for dist in ['iid','noniid']:
    print(dist,'unshifted exact',round(mean(sel(M,'exact',['honest'],(dist,),0)),2),round(mean(sel(M,'exact',['honest'],(dist,),0),'f1'),2),
          'combined',round(mean(sel(M,'combined',['honest'],(dist,),0)),2))
    for c in ['shift_mild_all','shift_strong_all','shift_strong_minority']:
        rr=sel(M,'combined',[c],(dist,))
        if not rr: continue
        f=rr[0]['frac']
        print(f" {c}: exact={mean(sel(M,'exact',[c],(dist,))):.2f}/{mean(sel(M,'exact',[c],(dist,)),'f1'):.2f} combined={mean(rr):.2f}/{mean(rr,'f1'):.2f}",
              (f"clean_only={mean(sel(M,'clean_only',[c],(dist,))):.2f}/{mean(sel(M,'clean_only',[c],(dist,)),'f1'):.2f}" if sel(M,'clean_only',[c],(dist,)) else ''),
              '| combined-exact',boot(M,'combined','exact',[c],(dist,)))
        print('   shifted clients',flags(rr),'| clean clients',flags(rr,'honest') if f else 'n/a (all shifted)')
print("\n== EXP6 timing/comms ==")
for p in ['main','scale']:
    ts=[json.load(open(f)) for f in sorted(glob.glob(f'times7_{p}_shard*.json'))]
    psd=sum([t['psd_times'] for t in ts],[]); at=sum([t['a_times'] for t in ts],[])
    print(p,f"PSD eigvalsh n={len(psd)} mean={np.mean(psd):.3f} median={np.median(psd):.3f} max={np.max(psd):.3f}; A-check calls n={len(at)} mean={np.mean(at):.3f}; peak RSS KB {[t['peak_rss_kb'] for t in ts]}")
for N in [10,20,50,100]:
    rr=[r for r in M+S if r['method']=='combined' and r['N']==N]
    sp=[s for s in splits if s['N']==N]
    if rr: print(f"N={N} combined B+A check mean={np.mean([r['t_agg'] for r in rr]):.3f}s median={np.median([r['t_agg'] for r in rr]):.3f} n={len(rr)}; base feas+PSD all clients mean={np.mean([s['t_feas_psd_base'] for s in sp]):.2f}s")
K=924
for C in [2,10,37]:
    full=(K*K+K*C+C)*8+8; packed=(K*(K+1)//2+K*C+C)*8+8
    print(f"C={C}: A {K*K*8} B {K*C*8} counts {C*8+8} total {full} bytes = {full/1e6:.3f} MB ({full/2**20:.3f} MiB); theoretical packed-sym float64 {packed} ({packed/1e6:.3f} MB); theoretical packed float32 matrices+counts {(K*(K+1)//2+K*C)*4+C*8+8}")
print('A entries',K*K,'packed',K*(K+1)//2)
# per-dataset CSV
outpath='../results/fed2rc_per_dataset.csv'
rows=[]
def add_csv(R,source):
    g=collections.defaultdict(list)
    for r in R: g[(source,r.get('set'),r['ds'],r['N'],r['dist'],r['cond'],r['frac'],r['method'])].append(r)
    for k,v in sorted(g.items(),key=lambda x:str(x[0])):
        rows.append(list(k)+[len(set(r['seed'] for r in v)),round(mean(v),4),round(mean(v,'f1'),4)])
add_csv(R6,'results6'); add_csv(M+S,'revision')
with open(outpath,'w',newline='') as fh:
    w=csv.writer(fh); w.writerow(['source','set','dataset','N','distribution','condition','fraction','method','seeds','accuracy_mean_pct','macro_f1_mean_pct']); w.writerows(rows)
print('CSV',os.path.abspath(outpath),len(rows),'rows')
