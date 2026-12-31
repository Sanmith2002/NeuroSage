"""NeuroSage | Experiment 02 | Practice only, five invented cases.

Save beside experiment_01.py, predictions.csv and outcomes.csv. Run python experiment_02.py.
No extra packages. This script reads the original files without changing them.
"""
from statistics import mean
from experiment_01 import LABELS, read_cases, binary, select

COVERAGES = (100, 80, 60, 40, 20)


def plan(predictions):
    """Use exactly the same confidence ranking as Experiment 01."""
    if len(predictions) != 5:
        raise ValueError("This exercise needs the five original practice cases.")
    return {level: select(predictions, level) for level in COVERAGES}


def measure(predictions, outcomes, selections):
    """Check decisions only after choosing what to keep at every coverage."""
    if set(outcomes) != set(predictions):
        raise ValueError("Case IDs must match in the two CSV files.")
    wrong = {}
    for label in LABELS:
        wrong[label] = {
            case for case, row in predictions.items()
            if binary(row["pred_" + label]) != binary(outcomes[case]["y_" + label])
        }

    results = []
    for level, kept in selections.items():
        # Each kept decision is a (case, pathology) pair.
        counts = {label: len(kept[label] & wrong[label]) for label in LABELS}
        n = sum(len(kept[label]) for label in LABELS)
        errors = sum(counts.values())
        risks = {label: counts[label] / len(kept[label]) for label in LABELS}
        risks["overall"] = errors / n
        results.append((level, n, errors, risks))
    return results, wrong


def main():
    fields = [prefix + label for label in LABELS for prefix in ("p_", "pred_")]
    predictions = read_cases("predictions.csv", fields)
    selections = plan(predictions)
    outcomes = read_cases("outcomes.csv", ["y_" + label for label in LABELS])
    results, wrong = measure(predictions, outcomes, selections)

    print("NeuroSage | Experiment 02 | Invented examples only")
    print("Risk = wrong decisions kept / all decisions kept")
    print("Coverage   Kept  Errors      ADNC      Lewy  Vascular   Overall")
    columns = (*LABELS, "overall")
    for level, n, errors, risks in results:
        values = "".join(f"{risks[col]:>10.2%}" for col in columns)
        print(f"{level:>7}% {n:>6}{errors:>8}{values}")

    # Each step adds one decision per pathology. The discrete area is
    # the mean risk over all five equally spaced, nonzero coverage levels.
    areas = [mean(risks[col] for _, _, _, risks in results) for col in columns]
    print("Discrete AURC".ljust(23) + "".join(f"{a:>10.4f}" for a in areas))
    print("Overall uses equal coverage per pathology, with no global re-ranking.")

    print("\nLewy decisions, from highest to lowest confidence")
    print("Case   P(present)   Pred   Confidence   Result   First kept at")
    previous = set()
    for level in reversed(COVERAGES):
        current = selections[level]["lewy"]
        case, = current - previous
        row = predictions[case]
        p = float(row["p_lewy"])
        pred = binary(row["pred_lewy"])
        confidence = p if pred == 1 else 1 - p
        result = "wrong" if case in wrong["lewy"] else "correct"
        print(f"{case:<7}{p:>10.0%}{pred:>7}{confidence:>13.0%}"
              f"{result:>10}{level:>13}%")
        previous = current


if __name__ == "__main__":
    main()
