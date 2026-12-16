import json, collections, math
rows=[]; jr=[]; sp=[]; tm=[]
for s in range(3):
 rows+=json.load(open(f'results9_shard{s}.json')); jr+=json.load(open(f'joint9_clients_shard{s}.json'))
 sp+=json.load(open(f'splits9_shard{s}.json')); t=json.load(open(f'joint9_times_shard{s}.json'))
 tm.append(dict(shard=s,wall_s=t['wall'],peak_rss_kb=t['peak_rss_kb'],n_a_times=len(t['a_times']),n_psd_times=len(t['psd_times'])))
keys=[(r['ds'],r['seed'],r['dist'],r['cond'],r['method']) for r in rows]
jkeys=[(r['ds'],r['seed'],r['dist'],r['cond'],r['client']) for r in jr]
js=[r for r in rows if r['cond']=='joint_smart' and r['method']=='combined_joint']
out=dict(rows=len(rows),expected_rows=15*5*3*11*7,unique_rows=len(set(keys)),
 joint_client_rows=len(jr),expected_joint=15*5*3*11*10,unique_joint=len(set(jkeys)),
 splits=len(sp),expected_splits=225,
 datasets=sorted(set(r['ds'] for r in rows)),
 conds=collections.Counter(r['cond'] for r in rows),
 methods=collections.Counter(r['method'] for r in rows),
 dists=collections.Counter(r['dist'] for r in rows),
 finite_acc_f1=all(math.isfinite(r['acc']) and math.isfinite(r['f1']) for r in rows),
 acc_in_01=all(0<=r['acc']<=1 and 0<=r['f1']<=1 for r in rows),
 joint_smart_cells=len(js),
 joint_smart_47_objectives=all(len(r['meta']['objectives'])==47 and r['meta']['n_candidates']==47 for r in js),
 joint_smart_chosen_recorded=all(r['meta'].get('chosen') in r['meta']['objectives'] for r in js),
 numerical_joint_rows=sum(bool(r.get('numerical')) for r in jr),
 times=tm,
 per_dataset_rows=collections.Counter(r['ds'] for r in rows))
print(json.dumps(out,indent=1,default=dict))
json.dump(out,open('check9_completeness.json','w'),indent=1,default=dict)
