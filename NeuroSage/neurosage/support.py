"""Training-only transforms and pathology-specific reference evidence."""
import numpy as np
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from .adapter import BLOCKS, D, P, require, validate_x, align_y

class ReferenceBank:
    """Each row is a prior patient with out-of-sample predictions and outcomes."""
    def __init__(self, x, y, k=10):
        self.k = k
        cols = validate_x(x)
        require(cols, "Missing feature blocks. Use context mode for predictions alone.")
        self.truth = align_y(x,y)
        self.p = x[P].to_numpy(float)
        self.d = x[D].to_numpy(int)
        self.parts = []
        for group in BLOCKS:
            names = sorted(c for c in cols if c.startswith(group+"__"))
            if not names:
                continue
            # Only the reference patients define medians, scale and PCA axes.
            raw = x[names].to_numpy(float)
            live = np.isfinite(raw).any(axis=0)
            require(live.any(), "No usable reference data in "+group)
            names = [c for c,use in zip(names,live) if use]
            imp = SimpleImputer(strategy="median").fit(raw[:,live])
            imputed = imp.transform(raw[:,live])
            scale = StandardScaler().fit(imputed)
            z = scale.transform(imputed)
            cap = {"t1":24, "flair":12}.get(group)
            proj = None
            if cap and z.shape[1]>cap:
                proj = PCA(n_components=min(cap,len(x)-1),svd_solver="full").fit(z)
                z = proj.transform(z)
            norm = float(np.sqrt(np.var(z,axis=0).sum()))
            require(norm>1e-10, "Constant feature block: "+group)
            self.parts.append((names,imp,scale,proj,norm))
        self.z, missing = self.transform(x)
        require(not missing.any(), "Reference cases lack an entire block. Use a common complete set of blocks.")
        require(len(x)>=k, "Too few references for k.")

    def transform(self, x):
        blocks = []
        missing = np.zeros(len(x),dtype=bool)
        for names,imp,scale,proj,norm in self.parts:
            a = x[names].to_numpy(float)
            missing |= ~np.isfinite(a).any(axis=1)
            b = scale.transform(imp.transform(a))
            blocks.append((proj.transform(b) if proj is not None else b)/norm)
        return np.column_stack(blocks)/np.sqrt(len(blocks)), missing

    def signals(self, x, j, mode):
        """Return raw diagnostics and a mask of cases with inadequate evidence."""
        z, invalid = self.transform(x)
        p, d = x[P].to_numpy(float), x[D].to_numpy(int)[:,j]
        others = [a for a in range(3) if a!=j]
        out = []
        for i, query in enumerate(z):
            dist = np.linalg.norm(self.z-query, axis=1)
            nearest = np.sort(dist)[:self.k]
            row = {"global_distance": nearest.mean()}
            if mode!="global":
                # Use each reference patient's verified status, never the query outcome.
                agrees = self.truth[:,j]==d[i]
                pos = np.sort(dist[agrees])[:self.k]
                neg = np.sort(dist[~agrees])[:self.k]
                if min(len(pos),len(neg))<self.k:
                    raise ValueError("Insufficient reference examples in a pathology state for this k.")
                row["support_distance"] = pos.mean()
                row["opposing_distance"] = neg.mean()
                row["support_contrast"] = (neg.mean()-pos.mean())/(neg.mean()+pos.mean()+1e-9)
            if mode in ("history","context_history","full"):
                # Restrict to past decisions with the same sign. Only full also
                # prioritizes neighbours with similar OTHER predicted probabilities.
                pool = np.where(self.d[:,j]==d[i])[0]
                metric = dist**2
                if mode=="full":
                    metric = metric + np.mean((self.p[:,others]-p[i,others])**2,axis=1)
                order = pool[np.argsort(metric[pool],kind="stable")[:self.k]]
                invalid[i] |= len(order)<self.k
                errors = self.d[:,j]!=self.truth[:,j]
                base = (errors[pool].sum()+1)/(len(pool)+2)
                # Ten pseudo-observations shrink very noisy local rates.
                row["local_error"] = (errors[order].sum()+10*base)/(len(order)+10)
            out.append(row)
        return {key:np.array([r[key] for r in out]) for key in out[0]},invalid
