"""NeuroSage Experiment 03. Offline, Python 3.8+. Read START_HERE.md before using DEV."""
import argparse
import csv
import hashlib
import math
import sys
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

LABELS = ("AD", "VD", "LBD")  # Report order. Read columns by name, never position.
HEADERS = ["case_id", "fold"] + [f"{kind}_{label}" for kind in ("y", "p", "pred") for label in LABELS]
EXPECTED = {"AD": 217, "VD": 112, "LBD": 73}
TARGETS = (100, 80, 60, 40, 20)
HERE = Path(__file__).resolve().parent
DEV = HERE / "dev_oof.csv"


def demo_rows():
    # The 5 fictional Experiment 02 examples, reordered to AD, VD, LBD.
    pairs = [
        ((95, 9, 52), (1, 0, 0)), ((13, 22, 91), (0, 0, 0)),
        ((46, 85, 10), (0, 1, 0)), ((82, 47, 79), (1, 1, 1)),
        ((71, 65, 25), (1, 1, 0))]
    for i, (prob, truth) in enumerate(pairs, 1):
        row = dict(case_id=f"S{i:02d}", fold="fictional")
        for label, p, y in zip(LABELS, prob, truth):
            row["p_"+label] = str(p/100)
            row["pred_"+label] = str(int(p >= 50))  # only for fictional examples
            row["y_"+label] = str(y)
        yield row


def read_dev(path):
    if not path.is_file():
        raise ValueError("Put the partner's 336-row dev_oof.csv beside this script. Use --demo while waiting.")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        header = reader.fieldnames or []
        if len(set(header)) != len(header) or set(header) != set(HEADERS):
            raise ValueError("Use exactly the columns in dev_oof_template.csv. Check spelling, commas and duplicates.")
        rows = list(reader)
    if len(rows) != 336:
        raise ValueError(f"Expected 336 DEV patients. Found {len(rows)}. Keep the 84 test patients separate.")
    return rows


def validate(rows, dev=True):
    if dev and len(rows) != 336:
        raise ValueError("Expected exactly 336 DEV patients.")
    cases = set()
    folds = Counter()
    records = {label: [] for label in LABELS}
    for line, row in enumerate(rows, 2):
        if set(row) != set(HEADERS) or any(v is None or not v.strip() for v in row.values()):
            raise ValueError(f"Row {line} has missing or extra fields. Never convert unknown labels to zero.")
        case = row["case_id"].strip().casefold()
        if case in cases:
            raise ValueError(f"Duplicate case at row {line}. Use one random study code per unique patient.")
        cases.add(case)
        fold = row["fold"].strip().casefold()
        if fold in ("nan", "none", "null", "na", "test", "holdout") or case in ("nan","none","null","na"):
            raise ValueError(f"Invalid case or fold at row {line}.")
        folds[fold] += 1
        # Deterministic, outcome-independent ordering for tied scores. The case code is never exported.
        tie = hashlib.sha256(("NeuroSage03|" + case).encode()).hexdigest()
        for label in LABELS:
            values = []
            for prefix in ("p_", "pred_", "y_"):
                field = prefix + label
                try:
                    x = Decimal(row[field].strip())
                except InvalidOperation:
                    raise ValueError(f"Invalid number at row {line}, column {field}.") from None
                if not x.is_finite() or not 0 <= x <= 1 or (prefix != "p_" and x not in (0, 1)):
                    raise ValueError(f"Invalid value at row {line}, column {field}. Use 0/1 labels and probabilities in [0,1].")
                values.append(x)
            p, decision, truth = values
            # Respect the model's original binary decision even if its threshold differs from 0.5.
            score = p if decision else 1-p
            records[label].append((score, tie, int(decision), int(truth), float(p)))
    counts = {t: sum(r[3] for r in records[t]) for t in LABELS}
    if dev:
        if len(folds) != 5:
            raise ValueError("Expected five outer DEV folds. Check the export with your partner.")
        if counts != EXPECTED:
            raise ValueError(f"DEV positive counts {counts} disagree with page 3 ({EXPECTED}). Verify labels and cohort before continuing.")
    return records, counts, sorted(folds.values())


def audit_scores(records):
    # Direct pairwise AUC, half a win for ties.
    aucs, briers = [], []
    for label, sample in records.items():
        yes = [r[4] for r in sample if r[3]]
        no = [r[4] for r in sample if not r[3]]
        auc = math.fsum((a > b) + 0.5*(a == b) for a in yes for b in no)/(len(yes)*len(no))
        brier = math.fsum((r[4]-r[3])**2 for r in sample)/len(sample)
        aucs.append(auc)
        briers.append(brier)
        print(f"{label:4} pooled AUROC {auc:.4f}   Brier {brier:.4f}")
    print(f"Macro pooled AUROC {sum(aucs)/3:.4f}   Brier {sum(briers)/3:.4f}")
    print("Reported CV reference 0.7519 and 0.1685. Investigate differences in folds, pooling or calibration.")
    return sum(aucs)/3, sum(briers)/3


def evaluate(records):
    """Sort without outcomes. Compute risk at every k separately for each label."""
    n = len(records["AD"])
    curves = {}
    for label in LABELS:
        ranked = sorted(records[label], key=lambda r: (-r[0], r[1]))
        fp = fn = pos = 0
        curve = []
        for k, (score, _, pred, y, _) in enumerate(ranked, 1):
            fp += int(pred == 1 and y == 0)
            fn += int(pred == 0 and y == 1)
            pos += y
            curve.append((fp, fn, pos, (fp+fn)/k, k < n and ranked[k][0] == score))
        curves[label] = curve
    overall = []
    for k in range(1, n+1):
        entries = [curves[t][k-1] for t in LABELS]
        fp, fn, pos = [sum(row[j] for row in entries) for j in range(3)]
        overall.append((fp, fn, pos, (fp+fn)/(3*k), any(row[4] for row in entries)))
    curves["Overall"] = overall
    area = {t: math.fsum(row[3] for row in curve)/n for t, curve in curves.items()}
    return curves, area


def keep(n, target):
    return max(1, (n*target+50)//100)  # nearest integer, half up


def summarize(records, curves, area):
    n = len(records["AD"])
    print("\nTarget    Actual   Kept  Errors       AD       VD      LBD  Overall")
    for target in TARGETS:
        k = keep(n, target)
        fp, fn, _, _, tie = curves["Overall"][k-1]
        risks = " ".join(f"{c[k-1][3]:8.2%}" for c in curves.values())
        print(f"{target:4d}% {k/n:9.2%} {3*k:6} {fp+fn:7} {risks}" + (" *" if tie else ""))
    print("Discrete AURC".ljust(28) + " ".join(f"{a:8.4f}" for a in area.values()))
    print("Kept counts label decisions across three targets. * A confidence tie crosses this cutoff.")
    print("AURC uses every retained count per target. Overall averages the three risks at each count.")
    k = keep(n, 80)
    print(f"\nAt ~80% retain {k} of {n} decisions per target.")
    for t in LABELS:
        fp, fn, kept_pos, risk, _ = curves[t][k-1]
        print(f"{t:4}  risk {risk:7.2%}  false positives {fp:3}  false negatives {fn:3}  actual positives retained {kept_pos}/{curves[t][-1][2]}")


def save(curves, area, demo):
    mode = "fictional" if demo else "development"
    out = HERE / "results" / (mode + "_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    out.mkdir(parents=True)
    n = len(curves["AD"])
    with (out / "risk_coverage.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "target", "kept", "total", "coverage", "errors", "risk",
                    "false_positives", "false_negatives", "actual_positives_kept",
                    "actual_positives_total", "tie_at_boundary"])
        for t, curve in curves.items():
            mult = 3 if t == "Overall" else 1
            for k, (fp, fn, pos, risk, tie) in enumerate(curve, 1):
                w.writerow([mode,t,k*mult,n*mult,k/n,fp+fn,risk,fp,fn,pos,curve[-1][2],int(tie)])
    with (out / "summary.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "target", "discrete_aurc", "risk_all", "risk_near_80", "actual_coverage_near_80"])
        k = keep(n, 80)
        for t, a in area.items():
            w.writerow([mode,t,a,curves[t][-1][3],curves[t][k-1][3],k/n])
    print(f"Saved aggregate tables under results/{out.name}/")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--demo", action="store_true", help="Replay the five fictional Experiment 02 cases")
    g.add_argument("--check", action="store_true", help="Check the development export only")
    g.add_argument("--run", action="store_true", help="Evaluate the development confidence baseline")
    args = ap.parse_args()
    if args.demo:
        print("NeuroSage 03 | FICTIONAL self-test only | Experiment 02 replay")
        records, counts, sizes = validate(list(demo_rows()), dev=False)
    else:
        print("NeuroSage 03 | DEV only | MM_LateFusion_FullNACC_MRI")
        records, counts, sizes = validate(read_dev(DEV))
        print("336 unique codes. Outer fold sizes (sorted)", sizes)
        print("Positive counts", counts)
        print("Structure matches report. Confirm out-of-fold provenance separately with your partner.")
        audit_scores(records)
        if args.check:
            return
        print("Exploratory development results. Do not use as independent test performance.")
    curves, area = evaluate(records)
    if args.demo:
        if round(area["Overall"], 4) != 0.1789 or curves["Overall"][3][3] != 1/12:
            raise RuntimeError("Practice regression check failed.")
        print("PASS | 1 error in 12 retained decisions at 80% | overall AURC 0.1789")
    summarize(records, curves, area)
    save(curves, area, args.demo)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, csv.Error, OSError) as exc:
        print("Stopped.", exc, file=sys.stderr)
        sys.exit(1)
