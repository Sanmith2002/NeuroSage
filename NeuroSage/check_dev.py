"""Read only the Experiment 03 development CSV. No fitting, outcomes printed or files written."""
import argparse
from neurosage import read_dev

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv")
    args = ap.parse_args()
    try:
        x, _, folds = read_dev(args.csv)
    except (ValueError,OSError,UnicodeError) as exc:
        # Avoid displaying raw CSV tokens or paths in shared console output.
        print("CHECK FAILED:",type(exc).__name__)
        print("Check the file path, D-codes, 336 rows, folds, outcomes and original cutoffs locally.")
        return 1
    print(f"PASS | {len(x)} DEV cases | {folds.nunique()} folds | order AD, VD, LBD")
    print("Original decisions match the export rules. Prediction provenance remains unverified.")
    print("Available: confidence and predicted context. Clinical/MRI support requires separate features.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
