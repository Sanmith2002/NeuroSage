"""Learn a score for errors, then lock a separate policy for each label."""
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from .adapter import P,D,LABELS,validate_x,align_y,require
from .support import ReferenceBank

MODES = ("confidence","target","context","global","support","history","context_support","context_history","full")
BANK_MODES = {"global","support","history","context_support","context_history","full"}

def codes(x):
    return {s.casefold() for s in x.index}

class ReliabilityLayer:
    """Fit a fresh instance for each split and variant. Never updates the base model."""
    def __init__(self, mode="context", k=10):
        require(mode in MODES, "Unknown mode.")
        require(isinstance(k,int) and k>=1, "k must be a positive integer.")
        self.mode, self.k = mode,k
        self.stage = "new"

    def _check(self,x):
        cols = validate_x(x)
        require(cols==self.schema, "Inconsistent feature blocks. Check feature names.")
        require(not (codes(x) & self.used), "Patient overlap across roles.")

    def _signals(self,x,j):
        prob = x[P].to_numpy(float)
        decision = x[D].to_numpy(int)[:,j]
        conf = np.where(decision==1,prob[:,j],1-prob[:,j])
        vals = {"confidence":conf, "decision":decision}
        invalid = np.zeros(len(x),dtype=bool)
        if self.mode in BANK_MODES:
            more,invalid = self.bank.signals(x,j,self.mode)
            vals.update(more)
        if self.mode in {"context","full","context_support","context_history"}:
            for a,t in enumerate(LABELS):
                if a!=j:
                    vals["other_"+t] = prob[:,a]
                    vals["confidence_x_"+t] = conf*prob[:,a]
        return pd.DataFrame(vals,index=x.index), invalid

    def fit(self,x,y,*,reference=None):
        """x and y train error estimators. reference=(X_ref,y_ref) has disjoint IDs."""
        require(self.stage=="new", "Create a fresh layer for each fit.")
        self.schema = validate_x(x)
        self.used = codes(x)
        truth = align_y(x,y)
        if self.mode in BANK_MODES:
            require(reference is not None, "Need a disjoint feature reference bank.")
            xr,yr = reference
            self._check(xr)
            xr = xr.sort_index()
            self.bank = ReferenceBank(xr,yr,self.k)
            self.used.update(codes(xr))
        elif reference is not None:
            raise ValueError("No reference bank needed in this mode.")
        self.models = []
        for j,t in enumerate(LABELS):
            a,bad = self._signals(x,j)
            if self.mode=="confidence":
                self.models.append(None)
                continue
            e = (truth[:,j]!=x[D[j]].to_numpy()).astype(int)
            require(np.unique(e[~bad]).size==2, "Need both errors and correct cases for "+t)
            model = make_pipeline(StandardScaler(),LogisticRegression(C=0.25,max_iter=1000))
            self.models.append(model.fit(a.loc[~bad],e[~bad]))
        self.stage = "fitted"
        return self

    def _score(self,x,j):
        a,bad = self._signals(x,j)
        if self.mode=="confidence":
            score = 1-a.confidence.to_numpy()
        else:
            score = self.models[j].predict_proba(a)[:,1]
        return a,np.where(bad,np.inf,score),bad

    def set_policy(self,x,coverage=0.8):
        """Choose each cutoff on disjoint, unlabeled policy rows. Lower score is better."""
        require(self.stage=="fitted","Fit first. A locked policy cannot be changed.")
        require(0<coverage<=1,"Invalid target coverage.")
        self._check(x)
        k = max(1,int(len(x)*coverage+.5))
        limits, achieved = {},{}
        for j,t in enumerate(LABELS):
            _,scores,_ = self._score(x,j)
            cut = float(np.sort(scores)[k-1])
            require(np.isfinite(cut), "Too few supported cases to meet the requested coverage.")
            limits[t] = cut
            achieved[t] = float(np.mean(scores<=cut))
        self.thresholds = limits
        self.policy_coverage = achieved
        self.used.update(codes(x))
        self.stage = "locked"
        return self

    def assess(self,x):
        """No y argument. One or more unseen cases. Keep original binary predictions."""
        require(self.stage=="locked","Set a policy before assessment.")
        self._check(x)
        rows = []
        for j,t in enumerate(LABELS):
            a,r,bad = self._score(x,j)
            for i,idx in enumerate(x.index):
                keep = bool(r[i]<=self.thresholds[t])
                reason = ("insufficient_evidence" if bad[i] else
                          "within_cutoff" if keep else "above_cutoff")
                row = dict(case_id=idx,label=t,p_present=x.iloc[i][P[j]],
                           pred=int(x.iloc[i][D[j]]),confidence=a.iloc[i]["confidence"],
                           error_score=np.nan if bad[i] else r[i],cutoff=self.thresholds[t],
                           action="KEEP" if keep else "DEFER",reason=reason)
                for name in ("global_distance","support_distance","opposing_distance",
                             "support_contrast","local_error"):
                    if name in a:
                        row[name] = np.nan if bad[i] else a.iloc[i][name]
                rows.append(row)
        return pd.DataFrame(rows)
