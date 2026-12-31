"""Convert partner's saved predictions to Experiment 03 CSV (DEV only)."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LABELS = ("AD", "VD", "LBD")
MODEL = "MM_LateFusion_FullNACC_MRI"
EXPECTED = (217, 112, 73)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trust-source", action="store_true",
                        help="Permit reading object-array IDs in a trusted partner archive")
    args = parser.parse_args()
    summary = json.loads((HERE / "best_model_selection_summary.json").read_text(encoding="utf-8-sig"))
    if summary["best_multimodal_overall"] != MODEL:
        raise ValueError("Model differs from the reviewed handoff.")
    meta = summary["best_mm_calibration"]
    if meta["use_platt_cal"] is not False:
        raise ValueError("This converter is for the reviewed RAW-probability winner only.")
    cutoffs = np.asarray(meta["thresholds_oof"], dtype=float)
    if cutoffs.shape != (3,) or not np.allclose(cutoffs, [0.43, 0.31, 0.21], rtol=0, atol=1e-9):
        raise ValueError("Cutoffs differ from the reviewed handoff.")
    # Reproduce the original F1 threshold grid to preserve floating-point boundaries.
    grid = np.linspace(0.15, 0.85, 71)
    cutoffs = np.array([grid[np.argmin(abs(grid-t))] for t in cutoffs])

    # Never load test arrays or the trained model bundle.
    with np.load(HERE / "all_model_predictions.npz", allow_pickle=args.trust_source) as archive:
        y = archive["y_dev"]
        p = archive[f"oof__{MODEL}"]
        folds = archive["folds"]
        ids = archive["dev_ids"]
    if y.shape != (336, 3) or p.shape != y.shape or folds.shape != (336,) or ids.shape != (336,):
        raise ValueError("Unexpected DEV dimensions. Verify the archive version.")
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Ground truth must contain known binary outcomes.")
    if tuple(y.sum(axis=0)) != EXPECTED:
        raise ValueError("Positive counts differ from the handoff; investigate.")
    if not np.isfinite(p).all() or not ((p >= 0) & (p <= 1)).all():
        raise ValueError("Invalid probabilities.")
    if set(folds.tolist()) != set(range(5)):
        raise ValueError("Expected folds 0–4.")
    codes = [str(x).strip().casefold() for x in ids]
    if len(set(codes)) != 336 or any(x in ("", "nan", "none", "null", "na") for x in codes):
        raise ValueError("Duplicate or missing DEV patient IDs.")

    decisions = (p >= cutoffs).astype(int)
    headers = ["case_id", "fold"] + [f"{kind}_{t}" for kind in ("y", "p", "pred") for t in LABELS]
    # Sequential study codes follow original archive order; keep stable for later joins.
    path = HERE / "dev_oof.csv"
    with path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(headers)
        for i in range(336):
            writer.writerow([f"D{i+1:04d}", int(folds[i]), *y[i].astype(int),
                             *map(float, p[i]), *decisions[i]])
    print("DEV export created: dev_oof.csv")
    print("Patients: 336 | Folds: 5 | Label decisions: 1008")
    print("Positive counts AD/VD/LBD:", tuple(int(v) for v in y.sum(axis=0)))
    print("Calibration: raw probabilities | Cutoffs: 0.43, 0.31, 0.21")
    print("Exploratory only: fusion cross-fitting and global DEV thresholds require audit.")
    print("Next: python experiment_03.py --check")


if __name__ == "__main__":
    main()
