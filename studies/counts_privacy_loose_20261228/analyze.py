import json, os, glob
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
rows=[json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE,"tasks","*.json")))]
att=[r for r in rows if r.get("attempted")]
smoke=json.load(open(os.path.join(HERE,"smoke.json")))
cpu=sum(r["cpu_s"] for r in rows)+smoke["cpu_s"]
out=dict(tasks=len(rows),attempted=len(att),
  failures=[r["task"]["id"] for r in rows if not r.get("attempted")],
  cpu_total=cpu,cap=2000)
def agg(key):
    det={}
    for fam in ["inflate","swap","replay","forged"]:
        d=sum(r["counts"][key][fam][0] for r in att); t=sum(r["counts"][key][fam][1] for r in att)
        det[fam]=dict(detected=d,total=t,rate=(d/t if t else None))
    td=sum(v["detected"] for v in det.values()); tt=sum(v["total"] for v in det.values())
    return det,td,tt,(td/tt if tt else None)
mat,md,mt,mrate=agg("material"); allc,ad,at,arate=agg("detect")
hon_ok=sum(r["counts"]["honest_ok"] for r in att); hon_tot=sum(r["counts"]["honest_tot"] for r in att)
out["counts"]=dict(material_families=mat,material_detected=md,material_total=mt,
  material_rate=mrate,all_families=allc,all_detected=ad,all_total=at,all_rate=arate,
  honest_ok=hon_ok,honest_tot=hon_tot,honest_accept=hon_ok/hon_tot)
out["counts_gates"]=dict(material_rate_ge_0p90=bool(mrate>=0.90),
  honest_accept_ge_0p99=bool(hon_ok/hon_tot>=0.99))
out["counts_pass"]=all(out["counts_gates"].values())
rel=[r["privacy"]["rel_err"] for r in att]
accdiff=[abs(r["privacy"]["acc_shared"]-r["privacy"]["acc_plain"])*100 for r in att]
corr=[r["privacy"]["share_corr_mean"] for r in att]
pd=sum(r["privacy"]["tamper_detect"] for r in att); pt=sum(r["privacy"]["tamper_tot"] for r in att)
out["privacy"]=dict(max_rel_err=max(rel),mean_rel_err=float(np.mean(rel)),
  max_acc_diff_pp=max(accdiff),share_corr_mean=float(np.mean(corr)),
  tamper_detected=pd,tamper_total=pt,tamper_rate=pd/pt)
out["privacy_gates"]=dict(max_rel_err_lt_1e_6=bool(max(rel)<1e-6),
  acc_diff_le_0p1pp=bool(max(accdiff)<=0.1),
  abs_corr_mean_lt_0p1=bool(abs(float(np.mean(corr)))<0.1),
  tamper_rate_ge_0p90=bool(pd/pt>=0.90))
out["privacy_pass"]=all(out["privacy_gates"].values())
# per dataset material rate + max rel err
out["per_dataset"]={}
for ds in sorted(set(r["task"]["dataset"] for r in att)):
    rr=[r for r in att if r["task"]["dataset"]==ds]
    d=sum(r["counts"]["material"][f][0] for r in rr for f in mat)
    t=sum(r["counts"]["material"][f][1] for r in rr for f in mat)
    out["per_dataset"][ds]=dict(material=f"{d}/{t}",rate=d/t if t else None,
        max_rel_err=max(r["privacy"]["rel_err"] for r in rr))
json.dump(out,open(os.path.join(HERE,"result.json"),"w"),indent=1)
print(json.dumps(out,indent=1))
