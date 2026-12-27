"""NeuroSage practice exercise. Run python start.py with Python 3.9+.
No installation, training, or network access. All supplied rows are invented.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = ("adnc", "lewy", "vascular")
KEEP_PERCENT = 80  # Classroom example, applied separately to each column.


def read_cases(filename, fields):
    cases = {}
    with (HERE / filename).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"case_id"} | set(fields)
        if set(reader.fieldnames or []) != required:
            raise ValueError(f"{filename} must contain exactly {sorted(required)}")
        for row in reader:
            case_id = (row["case_id"] or "").strip()
            if not case_id or case_id in cases:
                raise ValueError(f"{filename} has a missing or repeated case_id")
            cases[case_id] = row
    if not cases:
        raise ValueError(f"No rows in {filename}")
    return cases


def binary(value):
    if value not in ("0", "1"):
        raise ValueError("Each decision and observed outcome must be 0 or 1.")
    return int(value)


def select(predictions, percent):
    # This step cannot see the answers. Keep the most confident decisions.
    n = len(predictions)
    if not 0 < percent <= 100 or (n * percent) % 100:
        raise ValueError("Choose a coverage that keeps a whole number of cases.")
    number_to_keep = n * percent // 100
    kept = {}
    for label in LABELS:
        confidence = {}
        for case_id, row in predictions.items():
            p = float(row["p_" + label])  # Probability of presence
            if not 0 <= p <= 1:
                raise ValueError(f"Invalid probability for {case_id}, {label}")
            decision = binary(row["pred_" + label])
            confidence[case_id] = p if decision == 1 else 1 - p
        # For a tie, sort by case ID to make this demo repeatable.
        ranked = sorted(predictions, key=lambda key: (-confidence[key], key))
        kept[label] = set(ranked[:number_to_keep])
    return kept


def evaluate(predictions, kept, outcomes):
    if set(predictions) != set(outcomes):
        raise ValueError("Cases must match across the two files.")
    print("\nAfter selection, check each decision against the answer key.")
    print("Case    Pathology   P(present)   Pred   Action   Truth   Original decision")
    errors = {label: [] for label in LABELS}
    for case_id, row in predictions.items():
        for label in LABELS:
            actual = binary(outcomes[case_id]["y_" + label])
            decision = binary(row["pred_" + label])
            if decision != actual:
                errors[label].append(case_id)
            action = "KEEP" if case_id in kept[label] else "DEFER"
            result = "wrong" if decision != actual else "correct"
            p = float(row["p_" + label])
            print(f"{case_id:<8}{label:<12}{p:>7.0%}       {decision}      "
                  f"{action:<9}{actual}       {result}")
    print("\nPathology   Kept    Errors before     Errors among kept")
    n = len(predictions)
    for label in LABELS:
        k = len(kept[label])
        misses = len(set(errors[label]) & kept[label])
        print(f"{label:<12}{k}/{n}     {len(errors[label])}/{n}               "
              f"{misses}/{k} ({misses/k:.0%})")


def main():
    print("NeuroSage | Practice only | Invented examples | Confidence baseline")
    fields = [prefix + label for label in LABELS for prefix in ("p_", "pred_")]
    predictions = read_cases("predictions.csv", fields)
    kept = select(predictions, KEEP_PERCENT)
    print(f"\nKeep {KEEP_PERCENT}% per pathology. Decisions made before reading outcomes.")
    for label in LABELS:
        print(f"{label:<12}Defer {', '.join(sorted(set(predictions) - kept[label])) or 'none'}")
    outcomes = read_cases("outcomes.csv", ["y_" + label for label in LABELS])
    evaluate(predictions, kept, outcomes)


if __name__ == "__main__":
    main()
