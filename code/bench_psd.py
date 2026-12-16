import numpy as np,time,os
rng=np.random.default_rng(0)
for K in [924,2000,5000]:
    Z=rng.random((50,K)); A=Z.T@Z; A=(A+A.T)/2
    ts=[]
    for _ in range(3 if K<5000 else 2):
        t=time.time(); e=np.linalg.eigvalsh(A); ts.append(time.time()-t)
    print(f"K={K} eigvalsh times={[round(x,2) for x in ts]} mean={np.mean(ts):.2f}s threads_env OMP={os.environ.get('OMP_NUM_THREADS')} OPENBLAS={os.environ.get('OPENBLAS_NUM_THREADS')}")
