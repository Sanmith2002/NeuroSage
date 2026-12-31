"""Named, patient-indexed interfaces for the frozen late-fusion model."""
from pathlib import Path
import csv
import numpy as np
import pandas as pd

LABELS = ("AD", "VD", "LBD")
MODEL = "MM_LateFusion_FullNACC_MRI"
P = ["p_" + t for t in LABELS]
D = ["pred_" + t for t in LABELS]
Y = ["y_" + t for t in LABELS]
BLOCKS = ("clinical", "morph", "t1", "flair")
# Same grid and boundary behavior as prepare_dev_oof.py.
GRID = np.linspace(.15, .85, 71)
CUTS = np.array([GRID[np.argmin(abs(GRID-v))] for v in (.43,.31,.21)])

def require(condition, message):
    if not condition:
        raise ValueError(message)

def check_index(frame):
    require(isinstance(frame, pd.DataFrame) and len(frame) > 0, "Expected a nonempty table.")
    require(frame.index.name == "case_id", "Use a stable case_id index.")
    ids = [str(s).strip().casefold() for s in frame.index]
    require(all(isinstance(s,str) and s == s.strip() for s in frame.index)
            and not set(ids).intersection({"", "nan", "na", "null", "none"})
            and len(set(ids)) == len(ids), "Missing or duplicated patient code.")
    require(frame.columns.is_unique, "Duplicate column names.")

def validate_x(x):
    check_index(x)
    require(set(P+D).issubset(x.columns), "Missing named probabilities or decisions.")
    p = x[P].to_numpy(float)
    require(np.isfinite(p).all() and ((p>=0)&(p<=1)).all(), "Invalid probabilities.")
    require(np.isin(x[D].to_numpy(), [0,1]).all(), "Original decisions must be binary.")
    extra = set(x.columns) - set(P+D)
    require(all(isinstance(c,str) and c.partition("__")[0] in BLOCKS and c.partition("__")[2]
                for c in extra), "Input must exclude outcomes, folds and metadata.")
    if extra:
        a = x[sorted(extra)].to_numpy(float)
        require(not np.isinf(a).any(), "Infinite feature value.")
    return extra

def align_y(x, y):
    check_index(y)
    require(set(y.columns)==set(Y) and set(x.index)==set(y.index), "Outcomes do not match cases.")
    a = y.loc[x.index,Y].to_numpy()
    require(np.isin(a,[0,1]).all(), "Expected known 0/1 outcomes for each target.")
    return a.astype(int)

def predictions(case_id, probabilities, decisions=None):
    """Make one unlabeled query. Pass explicit binary decisions when available."""
    require(set(probabilities)==set(LABELS), "Provide AD, VD and LBD by name.")
    p = np.array([probabilities[t] for t in LABELS], float)
    if decisions is None:
        d = (p >= CUTS).astype(int)
    else:
        require(set(decisions)==set(LABELS), "Missing original decisions.")
        d = [decisions[t] for t in LABELS]
    row = pd.DataFrame([list(p)+list(d)], columns=P+D, index=pd.Index([case_id], name="case_id"))
    validate_x(row)
    return row

def read_dev(path):
    """Only the previously prepared Experiment 03 DEV file. No fitting or evaluation."""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader, [])
        expected = ["case_id","fold"] + P+D+Y
        require(len(header)==len(expected) and set(header)==set(expected), "Unexpected EXP03 header.")
        rows = list(reader)
    require(len(rows)==336 and all(len(r)==len(header) for r in rows), "Expected 336 complete DEV records.")
    df = pd.DataFrame(rows,columns=header).set_index("case_id").astype(float)
    x, y, f = df[P+D], df[Y], df["fold"]
    validate_x(x)
    require(set(x.index)=={f"D{i:04d}" for i in range(1,337)}, "Unexpected development codes.")
    require(tuple(align_y(x,y).sum(0))==(217,112,73), "Unexpected target totals.")
    require(set(f)==set(range(5)) and sorted(f.value_counts())==[67]*4+[68], "Unexpected DEV folds.")
    require(np.array_equal(x[P].to_numpy()>=CUTS,x[D].to_numpy()), "Check original decisions and thresholds.")
    return x, y, f.astype(int)

def attach_features(x, features):
    """Use an explicit, reviewed numeric feature allowlist with block prefixes."""
    validate_x(x)
    check_index(features)
    require(set(x.index)==set(features.index) and len(features.columns)>0, "Features and cases must match exactly.")
    joined = x.join(features, how="left", validate="one_to_one")
    validate_x(joined)
    return joined

def map_dev_features(path, x, y, folds, features, *, trusted_archive=False):
    """Local use only. features must be DEV-only, indexed by original NACCID.
    Check the D-code mapping against the archive before joining. No test keys.
    Set trusted_archive only for a verified archive that uses pickled object IDs.
    """
    validate_x(x)
    align_y(x,y)
    codes = [f"D{i:04d}" for i in range(1,337)]
    require(set(x.index)==set(codes) and folds.index.is_unique and set(folds.index)==set(codes),
            "Expected DEV case codes.")
    with np.load(path, allow_pickle=trusted_archive) as z:
        for name, arr in (("folds", folds.loc[codes].to_numpy()),
                          ("y_dev", y.loc[codes,Y].to_numpy()),
                          ("oof__"+MODEL, x.loc[codes,P].to_numpy())):
            orig = z[name]
            require(orig.shape==arr.shape and np.allclose(orig,arr,rtol=0,atol=1e-12),
                    "Archive and CSV do not match. Stop before ID mapping.")
        ids = z["dev_ids"]
    require(ids.shape==(336,) and features.index.name=="NACCID", "Expected NACCID-indexed DEV features.")
    def canon(v):
        if isinstance(v,bytes):
            v = v.decode()
        require(isinstance(v,str) and v.strip().casefold() not in {"", "none","nan","null","na"},
                "Invalid original identifier.")
        return v.strip().casefold()
    keys = list(map(canon,ids))
    source = features.copy()
    source.index = list(map(canon,source.index))
    require(source.index.is_unique and len(set(keys))==336 and set(keys)==set(source.index),
            "Need exactly one row per DEV patient and no extra patients.")
    out = source.loc[keys].copy()
    out.index = pd.Index(codes,name="case_id")
    return attach_features(x, out)
