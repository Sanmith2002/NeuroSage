import joblib


# Temporary placeholder for inspection only
class Platt:
    pass


model = joblib.load("nacc_multilabel_best.joblib")


# 1. Model metadata
print("\n========== MODEL INFORMATION ==========")

print("Model type:", type(model).__name__)
print("Available keys:", list(model.keys()))
print("Model name:", model["model_name"])
print("Target labels:", model["targets"])
print("Number of features:", len(model["features"]))
print("Feature names:", model["features"])
print("Thresholds:", model["thresholds"])
print("Note:", model["note"])


# 2. Inspect all trained fold models
print("\n========== ALL FOLD MODELS ==========")

print("Number of folds:", len(model["folds"]))

for i, fold in enumerate(model["folds"]):

    print(f"\nFold {i + 1} | Number of models: {len(fold)}")

    for j, pipeline in enumerate(fold):

        print(f"\n  Expected target: {model['targets'][j]}")
        print("  Pipeline steps:", list(pipeline.named_steps.keys()))

        estimator = pipeline.named_steps["m"]
        imputer = pipeline.named_steps["imp"]

        print("  Estimator:", type(estimator).__name__)
        print("  Imputer:", type(imputer).__name__)
        print("  Input features:", pipeline.n_features_in_)
        print("  Classes:", pipeline.classes_)
        print("  Supports predict_proba:",
              hasattr(pipeline, "predict_proba"))


# 3. Inspect Platt calibrators
print("\n========== CALIBRATOR DETAILS ==========")

for target, calibrator in model["calibrators"].items():

    print(f"\nTarget: {target}")
    print("Calibrator:", type(calibrator).__name__)
    print("Attributes:", list(vars(calibrator).keys()))

    lr = calibrator.lr

    print("Internal estimator:", type(lr).__name__)
    print("Coefficients:", getattr(lr, "coef_", None))
    print("Intercept:", getattr(lr, "intercept_", None))
    print("Classes:", getattr(lr, "classes_", None))
    print("Number of features:", getattr(lr, "n_features_in_", None))


print("\n========== INSPECTION COMPLETED ==========")