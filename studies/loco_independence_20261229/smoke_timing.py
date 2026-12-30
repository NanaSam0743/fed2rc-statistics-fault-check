#!/usr/bin/env python3
"""Timing-only smoke, non-panel seed 999. Prints no accuracies."""
import os
for _v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ.setdefault(_v,'1')
import json, sys, time
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
CODE=os.path.abspath(os.path.join(HERE,'..','..','code'))
sys.path.insert(0,CODE); os.chdir(CODE)
import common
common.BASE=os.path.abspath(os.path.join(HERE,'..','..','fed2rc'))  # local ucr.zip
import run as R, run4 as R4, run5 as R5, run6 as R6, run8_joint as R8, run9_joint as R9
import run14_loco_stage23 as R14
from common import load

def T(label, fn):
    t=time.process_time(); out=fn(); print(label, round(time.process_time()-t,2), flush=True); return out

tol=json.load(open(os.path.join(CODE,'joint_tolerances_locked.json')))
for ds in ('ECG200','WormsTwoClass'):
    X,y,Xt,yt=T(ds+' load', lambda: load(ds))
    X=np.nan_to_num(X); Xt=np.nan_to_num(Xt); C=len(set(y))
    print(ds,'ntrain',len(y),'ntest',len(yt),'C',C,'L',X.shape[1])
    seed=999
    idx=R4.partition(y,10,None,np.random.default_rng(5000+seed*10+0),5)
    Z,Zt=T(ds+' features', lambda: R.features(X,Xt,idx,seed))
    base=R.stats(Z,y,idx,C)
    base_feas=T(ds+' base_feas', lambda: [R5.feas_psd(c,C_expected=C) for c in base])
    base_joint=T(ds+' base_joint', lambda: [R8.joint_stats(c[0],c[1],c[3],C_expected=C) for c in base])
    dv=T(ds+' defence_weights honest', lambda: R14.defence_weights(base,base_feas,base_joint,tol,base,C_expected=C))
    # subset combined_w cost (9 clients) with feas_j-like entries
    jfl=[R8.flags(s,tol) for s in base_joint]
    feas_j=[(list(base_feas[i][0])+jfl[i], base_feas[i][1]) for i in range(10)]
    T(ds+' combined_w full (unbound feas)', lambda: R6.combined_w(base,feas_j,C_expected=C))
    sub=[base[i] for i in range(1,10)]; subf=[feas_j[i] for i in range(1,10)]
    T(ds+' combined_w subset9', lambda: R6.combined_w(sub,subf,C_expected=C))
    # cholesky solve 924
    from scipy.linalg import cho_factor, cho_solve
    A=sum(c[0] for c in base); B=sum(c[1] for c in base)
    T(ds+' cho_solve x10', lambda: [cho_solve(cho_factor((A+A.T)/2+np.eye(924)),B) for _ in range(10)])
    # joint_smart construction
    mal=[1,4]
    T(ds+' joint_smart construct', lambda: R9.joint_smart(base,mal,Z,y,idx,C,base_feas,base_joint,tol,seed,0))
print('SMOKE DONE')
