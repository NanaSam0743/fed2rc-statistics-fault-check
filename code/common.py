import zipfile, numpy as np, io, os
DS=["Crop","ElectricDevices","FordA","FordB","HandOutlines","MelbournePedestrian","NonInvasiveFetalECGThorax1","NonInvasiveFetalECGThorax2","PhalangesOutlinesCorrect","StarLightCurves","TwoPatterns","Wafer"]
BASE=os.path.dirname(os.path.abspath(__file__))
def load_ts(z,name,split):
    txt=z.read(f"{name}/{name}_{split}.ts").decode('utf-8',errors='ignore')
    lines=txt.splitlines(); i=[j for j,l in enumerate(lines) if l.strip().lower()=='@data'][0]
    X=[];y=[]
    for l in lines[i+1:]:
        l=l.strip()
        if not l: continue
        parts=l.rsplit(':',1); vals=[float(v) if v not in ('?','') else np.nan for v in parts[0].split(',')]
        X.append(vals); y.append(parts[1].strip())
    L=max(len(v) for v in X); X=[v+[0.0]*(L-len(v)) for v in X]
    return np.array(X,float),np.array(y)
def load(name):
    z=zipfile.ZipFile(os.path.join(BASE,'ucr.zip'))
    Xtr,ytr=load_ts(z,name,'TRAIN'); Xte,yte=load_ts(z,name,'TEST')
    classes=sorted(set(ytr)); mp={c:i for i,c in enumerate(classes)}
    return Xtr,np.array([mp[c] for c in ytr]),Xte,np.array([mp.get(c,-1) for c in yte])
