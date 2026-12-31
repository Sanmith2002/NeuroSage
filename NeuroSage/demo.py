"""Offline example with invented data. No NACC patient data or model needed."""
import numpy as np
import pandas as pd
from neurosage import ReliabilityLayer, attach_features
from neurosage.adapter import P,D,Y,CUTS

def synthetic(seed=14):
    rng = np.random.default_rng(seed)
    n = 420
    ids = pd.Index([f"demo{i}" for i in range(n)], name="case_id")
    z = rng.normal(size=(n,12))
    raw = z[:,:3]+.5*z[:,3:6]+rng.normal(0,.5,(n,3))+np.array([.4,-.7,-1.1])
    p = 1/(1+np.exp(-raw))
    y = pd.DataFrame((rng.random((n,3))<p).astype(int),index=ids,columns=Y)
    x = pd.DataFrame(p,index=ids,columns=P)
    x[D] = (p>=CUTS).astype(int)
    names = [f"clinical__c{i}" for i in range(4)]+[f"morph__m{i}" for i in range(8)]
    features = pd.DataFrame(z,index=ids,columns=names)
    return attach_features(x,features),y

def example(mode="full"):
    # Four non-overlapping groups. Only the first two supply outcomes.
    x,y = synthetic()
    if mode in ("context","target","confidence"):
        x = x[P+D]
        ref = None
    else:
        ref = x.iloc[:160],y.iloc[:160]
    layer = ReliabilityLayer(mode)
    layer.fit(x.iloc[160:330],y.iloc[160:330],reference=ref)
    layer.set_policy(x.iloc[330:410],coverage=.80)
    return layer,x.iloc[410:]

if __name__=="__main__":
    print("NeuroSage | FICTIONAL data | software demonstration only")
    for mode in ("context","full"):
        layer,unseen = example(mode)
        result = layer.assess(unseen.iloc[[0]])
        print("\nMode:",mode)
        print(result[["label","p_present","pred","confidence","error_score","cutoff","action"]]
              .round(3).to_string(index=False))
    print("\nScores above their own cutoff are deferred. Scores are uncalibrated.")
    print("No input files used. No patient records saved.")
