import json,glob,collections,statistics
import numpy as np
R=[];J=[];S=[]
for f in sorted(glob.glob('results9_shard*.json')):R+=json.load(open(f))
for f in sorted(glob.glob('joint9_clients_shard*.json')):J+=json.load(open(f))
for f in sorted(glob.glob('splits9_shard*.json')):S+=json.load(open(f))
DS=sorted(set(r['ds'] for r in R)); METH=['exact','combined','combined_joint','krum','dnc','dnc_full','oracle']
CONDS=['honest','scale','gaussian','labelflip','partial50','stealth25','boundary_eff','A_rank1','A_anti','combined_smart','joint_smart']
FIVE=CONDS[1:6]
def vals(ds,dists,conds,m,k='acc'):
 return np.array([np.mean([r[k]*100 for r in R if r['ds']==d and r['dist'] in dists and r['cond'] in conds and r['method']==m]) for d in ds])
def boot(x):
 rng=np.random.default_rng(0); b=[np.mean(rng.choice(x,len(x),replace=True)) for _ in range(5000)];return [float(np.percentile(b,2.5)),float(np.percentile(b,97.5))]
def comp(ds,dists,conds,a='combined_joint',b='combined',k='acc'):
 x=vals(ds,dists,conds,a,k)-vals(ds,dists,conds,b,k)
 return dict(diff=float(x.mean()),ci=boot(x),wins=int((x>1e-9).sum()),ties=int((abs(x)<=1e-9).sum()),losses=int((x<-1e-9).sum()),dz=float(x.mean()/x.std(ddof=1)) if x.std(ddof=1) else None,per_dataset={d:float(v) for d,v in zip(ds,x)})
def table(ds,dists,conds): return {m:dict(acc=float(vals(ds,dists,conds,m).mean()),f1=float(vals(ds,dists,conds,m,'f1').mean())) for m in METH}
out=dict(datasets=DS,tables={},comparisons={},conditions={})
groups={'honest_iid':(['iid'],['honest']),'honest_noniid':(['noniid'],['honest']),'honest_severe':(['severe'],['honest']),
'five_iid_noniid':(['iid','noniid'],FIVE),'five_severe':(['severe'],FIVE),
'existing_smart_iid_noniid':(['iid','noniid'],['combined_smart']),'existing_smart_severe':(['severe'],['combined_smart']),
'joint_smart_iid_noniid':(['iid','noniid'],['joint_smart']),'joint_smart_severe':(['severe'],['joint_smart'])}
for n,(di,co) in groups.items():
 out['tables'][n]=table(DS,di,co)
 out['comparisons'][n]={b:comp(DS,di,co,b=b) for b in ['combined','krum','dnc','dnc_full','oracle','exact']}
 out['comparisons'][n]['f1_vs_combined']=comp(DS,di,co,k='f1')
for dist in ['iid','noniid','severe']:
 for c in CONDS:
  n=f'{dist}_{c}'; out['conditions'][n]=dict(table=table(DS,[dist],[c]),joint_minus_current=comp(DS,[dist],[c]),f1_joint_minus_current=comp(DS,[dist],[c],k='f1'))
# weights/flags
def wstats(dists,conds,m):
 rows=[r for r in R if r['dist'] in dists and r['cond'] in conds and r['method']==m]; hon=[];mal=[]
 for r in rows:
  for i,w in enumerate(r['weights']): (mal if i in r['mal'] else hon).append(w)
 f=lambda x: dict(n=len(x),zero=float(np.mean(np.array(x)==0)*100) if x else None,down=float(np.mean((np.array(x)>0)&(np.array(x)<1))*100) if x else None,mean=float(np.mean(x)) if x else None)
 return dict(honest=f(hon),faulty=f(mal))
out['weights']={}
for n,(di,co) in groups.items(): out['weights'][n]={m:wstats(di,co,m) for m in ['combined','combined_joint','krum','dnc','dnc_full']}
for c in CONDS:
 for di in [['iid','noniid'],['severe']]: out['weights'][f"{'+'.join(di)}_{c}"]={m:wstats(di,[c],m) for m in ['combined','combined_joint']}
out['joint_flags']={}
for c in CONDS:
 for dist in ['iid','noniid','severe']:
  z={}
  for mal in [False,True]:
   rows=[r for r in J if r['cond']==c and r['dist']==dist and r['mal']==mal]
   z['faulty' if mal else 'honest']=dict(n=len(rows),any=float(np.mean([bool(r['flags']) for r in rows])*100) if rows else None,
    **{f:float(np.mean([f in r['flags'] for r in rows])*100) if rows else None for f in ['joint_range','joint_slack','joint_Bcount','joint_numerical']},
    worst_rho=max([r['rho'] for r in rows if r.get('rho') is not None],default=None),worst_slack=min([r['slack_norm'] for r in rows if r.get('slack_norm') is not None],default=None))
  out['joint_flags'][f'{dist}_{c}']=z
# honest margins all
h=[r for r in J if r['cond']=='honest']
out['honest_margins']=dict(n=len(h),flags=sum(bool(r['flags']) for r in h),worst_rho=max(r['rho'] for r in h),worst_slack=min(r['slack_norm'] for r in h),by_dist={d:dict(n=len([r for r in h if r['dist']==d]),flags=sum(bool(r['flags']) for r in h if r['dist']==d),worst_rho=max(r['rho'] for r in h if r['dist']==d),worst_slack=min(r['slack_norm'] for r in h if r['dist']==d)) for d in ['iid','noniid','severe']})
# chosen
out['chosen']={}
for c in ['combined_smart','joint_smart']:
 for dist in ['iid','noniid','severe','all']:
  rows=[r for r in R if r['cond']==c and r['method']=='combined_joint' and (dist=='all' or r['dist']==dist)]
  out['chosen'][f'{c}_{dist}']=dict(collections.Counter(r['meta'].get('chosen') for r in rows))
# sensitivity exclude variants; grouped pebble by averaging dataset values first (14 units)
sens=[d for d in DS if d not in ('MixedShapesSmallTrain','FacesUCR')]
out['sensitivity_excl_variants']={n:dict(table=table(sens,di,co),joint_minus_current=comp(sens,di,co)) for n,(di,co) in groups.items() if 'honest' not in n}
# grouped descriptive diffs
def grouped(di,co):
 x=vals(DS,di,co,'combined_joint')-vals(DS,di,co,'combined'); d=dict(zip(DS,x)); g=[v for k,v in d.items() if not k.startswith('GesturePebble')]+[np.mean([d['GesturePebbleZ1'],d['GesturePebbleZ2']])]
 return dict(units=len(g),diff=float(np.mean(g)),ci=boot(np.array(g)),wins=int((np.array(g)>0).sum()))
out['grouped_pebble']={n:grouped(di,co) for n,(di,co) in groups.items() if 'honest' not in n}
out['runtime']=dict(joint_client_s_mean=float(np.mean([r['t'] for r in J])),median=float(np.median([r['t'] for r in J])),max=float(max(r['t'] for r in J)),
 split_sizes=dict(min=min(min(s['sizes']) for s in S),median=float(np.median([x for s in S for x in s['sizes']])),max=max(max(s['sizes']) for s in S)),
 times=[json.load(open(f)) for f in sorted(glob.glob('joint9_times_shard*.json'))])
# remove long time lists
for t in out['runtime']['times']:
 for k in list(t):
  if isinstance(t[k],list): t[k]=dict(n=len(t[k]),mean=float(np.mean(t[k])) if t[k] else None,max=float(max(t[k])) if t[k] else None)
json.dump(out,open('analyze9_joint.json','w'),indent=1)
for n in groups:
 print('\n',n)
 print(' '.join(f"{m} {out['tables'][n][m]['acc']:.2f}/{out['tables'][n][m]['f1']:.2f}" for m in METH))
 for b in ['combined','krum','dnc','dnc_full','oracle']:
  c=out['comparisons'][n][b];print(f" joint-{b} {c['diff']:+.2f} CI[{c['ci'][0]:+.2f},{c['ci'][1]:+.2f}] W/T/L{c['wins']}/{c['ties']}/{c['losses']} dz{c['dz']}")
 print('weights',out['weights'][n]['combined'],out['weights'][n]['combined_joint'])
print('\nHONEST',out['honest_margins'])
print('\nCOND joint-current')
for c in CONDS:
 print(c,[(d,round(out['conditions'][f'{d}_{c}']['joint_minus_current']['diff'],2),round(out['conditions'][f'{d}_{c}']['table']['combined']['acc'],2),round(out['conditions'][f'{d}_{c}']['table']['combined_joint']['acc'],2),round(out['conditions'][f'{d}_{c}']['table']['oracle']['acc'],2)) for d in ['iid','noniid','severe']])
print('\nFLAGS faulty any/range/slack/count')
for c in CONDS[1:]: print(c,[(d,[round(out['joint_flags'][f'{d}_{c}']['faulty'][k],1) for k in ['any','joint_range','joint_slack','joint_Bcount']]) for d in ['iid','noniid','severe']])
print('\nCHOSEN joint',out['chosen']['joint_smart_all'])
print('CHOSEN severe',out['chosen']['joint_smart_severe'])
print('\nSENS',{k:round(v['joint_minus_current']['diff'],2) for k,v in out['sensitivity_excl_variants'].items()})
print('GROUPED',{k:round(v['diff'],2) for k,v in out['grouped_pebble'].items()})
print('RUNTIME',out['runtime'])
