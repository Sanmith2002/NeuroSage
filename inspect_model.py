import joblib


# Temporary placeholder for inspection only
class Platt:
    pass


model = joblib.load("nacc_multilabel_best.joblib")


def inspect_object(obj, indent=0, depth=0):

    prefix = " " * indent

    print(f"{prefix}Type: {type(obj).__name__}")

    if depth >= 4:
        return

    if isinstance(obj, dict):
        for key, value in obj.items():
            print(f"{prefix}  {key}:")
            inspect_object(value, indent + 4, depth + 1)

    elif isinstance(obj, (list, tuple)):
        print(f"{prefix}Length: {len(obj)}")

        if obj:
            print(f"{prefix}First element:")
            inspect_object(obj[0], indent + 4, depth + 1)

    elif isinstance(obj, (str, int, float, bool)):
        print(f"{prefix}Value: {obj}")

    else:
        print(f"{prefix}Class: {type(obj).__name__}")
        print(f"{prefix}Supports predict: {hasattr(obj, 'predict')}")
        print(f"{prefix}Supports predict_proba: {hasattr(obj, 'predict_proba')}")

        if hasattr(obj, "n_features_in_"):
            print(f"{prefix}Number of features: {obj.n_features_in_}")

        if hasattr(obj, "classes_"):
            print(f"{prefix}Classes: {obj.classes_}")

        if hasattr(obj, "named_steps"):
            print(f"{prefix}Pipeline steps: {list(obj.named_steps.keys())}")

        if hasattr(obj, "__dict__"):
            print(f"{prefix}Attributes: {list(vars(obj).keys())}")


print("\n========== MODEL INFORMATION ==========")

print("Model type:", type(model).__name__)
print("Available keys:", list(model.keys()))

print("\n========== METADATA ==========")

print("Model name:", model.get("model_name"))
print("Target labels:", model.get("targets"))
print("Number of features:", len(model.get("features", [])))
print("Feature names:", model.get("features"))
print("Thresholds:", model.get("thresholds"))
print("Note:", model.get("note"))

print("\n========== CALIBRATORS ==========")

inspect_object(model.get("calibrators"))

print("\n========== FOLD STRUCTURE ==========")

inspect_object(model.get("folds"))