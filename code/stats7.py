import json,glob,numpy as np
from scipy import stats
R=sum([json.load(open(f)) for f in sorted(glob.glob('results6_shard*.json'))],[])
R=[r for r in R if r['set']=='conf']
DS=sorted(set(r['ds'] for r in R))
six=['scale','gaussian','labelflip','partial50','stealth25','selfreported']
def per_ds(m,conds,dists,k='acc'):
    out={}
    for d in DS:
        v=[r[k]*100 for r in R if r['ds']==d and r['method']==m and r['cond'] in conds and r['dist'] in dists]
        if v: out[d]=float(np.mean(v))
    return out
def boot_ci(x):
    x=np.array(x); rng=np.random.default_rng(0); bs=[rng.choice(x,len(x)).mean() for _ in range(5000)]
    return [float(np.percentile(bs,2.5)),float(np.percentile(bs,97.5))]
comps=[]
for b in ['krum','dnc','dnc_full','ours_psd','oracle']: comps.append((f'main-six combined vs {b}',six,('iid','noniid'),'combined',b))
comps += [('psd_smart combined vs ours_psd',['psd_smart'],('iid','noniid'),'combined','ours_psd'),
('psd_smart combined vs oracle',['psd_smart'],('iid','noniid'),'combined','oracle'),
('combined_smart combined vs oracle',['combined_smart'],('iid','noniid'),'combined','oracle'),
('combined_smart severe combined vs oracle',['combined_smart'],('severe',),'combined','oracle'),
('combined_smart combined vs dnc_full',['combined_smart'],('iid','noniid'),'combined','dnc_full')]
res=[]
for name,conds,dists,a,b in comps:
    A,B=per_ds(a,conds,dists),per_ds(b,conds,dists); ds=sorted(A); dif=np.array([A[d]-B[d] for d in ds])
    Af,Bf=per_ds(a,conds,dists,'f1'),per_ds(b,conds,dists,'f1'); difF=np.array([Af[d]-Bf[d] for d in ds])
    nz=dif[np.abs(dif)>1e-12]
    if len(nz):
        w=stats.wilcoxon(dif)  # scipy default: zero_method wilcox (drops zeros)
        ranks=stats.rankdata(np.abs(nz)); rb=float((ranks[nz>0].sum()-ranks[nz<0].sum())/ranks.sum())
        p=float(w.pvalue); W=float(w.statistic)
    else: p,W,rb=1.0,0.0,0.0
    res.append(dict(comparison=name,n_datasets=len(ds),n_nonzero=int(len(nz)),mean_diff=float(dif.mean()),ci95=boot_ci(dif),
        wins=int((dif>1e-9).sum()),ties=int((np.abs(dif)<=1e-9).sum()),losses=int((dif<-1e-9).sum()),
        cohen_dz=float(dif.mean()/dif.std(ddof=1)) if dif.std(ddof=1)>0 else None,rank_biserial=rb,
        wilcoxon_W=W,p_raw=p,f1_mean_diff=float(difF.mean()),f1_ci95=boot_ci(difF),per_dataset_diff={d:float(A[d]-B[d]) for d in ds}))
# Holm
order=np.argsort([r['p_raw'] for r in res]); m=len(res); prev=0
for rank,i in enumerate(order):
    v=min(1.0,(m-rank)*res[i]['p_raw']); prev=max(prev,v); res[i]['p_holm']=float(prev)
f1means={}
for name,conds,dists in [('main_six',six,('iid','noniid')),('psd_smart',['psd_smart'],('iid','noniid')),
    ('combined_smart',['combined_smart'],('iid','noniid')),('combined_smart_severe',['combined_smart'],('severe',))]:
    f1means[name]={}
    for meth in ['exact','krum','dnc','dnc_full','ours_psd','aside_only','combined','oracle']:
        v=per_ds(meth,conds,dists,'f1'); x=np.array([v[d] for d in sorted(v)])
        va=per_ds(meth,conds,dists); xa=np.array([va[d] for d in sorted(va)])
        f1means[name][meth]=dict(f1_mean=float(x.mean()),f1_ci95=boot_ci(x),acc_mean=float(xa.mean()),acc_ci95=boot_ci(xa))
# descriptive grouping of obvious variants (no new tests)
groups={'CricketX':'Cricket','CricketY':'Cricket','CricketZ':'Cricket','AllGestureWiimoteX':'Wiimote','AllGestureWiimoteY':'Wiimote','AllGestureWiimoteZ':'Wiimote',
'EOGHorizontalSignal':'EOG','EOGVerticalSignal':'EOG','LargeKitchenAppliances':'Kitchen','SmallKitchenAppliances':'Kitchen'}
grouped={}
for r in res:
    g={}
    for d,v in r['per_dataset_diff'].items(): g.setdefault(groups.get(d,d),[]).append(v)
    gm={k:float(np.mean(v)) for k,v in g.items()}
    grouped[r['comparison']]=dict(n_groups=len(gm),group_mean_diff=float(np.mean(list(gm.values()))),
        wins=int(sum(v>1e-9 for v in gm.values())),losses=int(sum(v<-1e-9 for v in gm.values())))
json.dump(dict(family=res,method_means=f1means,grouped_descriptive=grouped),open('stats7.json','w'),indent=1)
for r in res:
    print(f"{r['comparison']}: diff {r['mean_diff']:+.2f} [{r['ci95'][0]:+.2f},{r['ci95'][1]:+.2f}] W/T/L {r['wins']}/{r['ties']}/{r['losses']} n={r['n_datasets']} nz={r['n_nonzero']} dz={r['cohen_dz']:.2f} rb={r['rank_biserial']:.2f} p={r['p_raw']:.3g} holm={r['p_holm']:.3g} | F1 {r['f1_mean_diff']:+.2f} [{r['f1_ci95'][0]:+.2f},{r['f1_ci95'][1]:+.2f}]")
print()
for k,v in f1means.items():
    print(k, {m:f"{d['acc_mean']:.2f}/{d['f1_mean']:.2f} F1CI[{d['f1_ci95'][0]:.1f},{d['f1_ci95'][1]:.1f}]" for m,d in v.items()})
print('\ngrouped descriptive',json.dumps(grouped,indent=1))
