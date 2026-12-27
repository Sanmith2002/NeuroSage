import joblib


# Platt class required for loading the saved model
class Platt:

    def get_details(self):
        lr = getattr(self, "lr", None)

        if lr is None:
            return {"error": "Internal logistic regression model not found"}

        return {
            "Internal estimator": type(lr).__name__,
            "Coefficients": getattr(lr, "coef_", None),
            "Intercept": getattr(lr, "intercept_", None),
            "Classes": getattr(lr, "classes_", None),
            "Number of features": getattr(lr, "n_features_in_", None),
            "Parameters": lr.get_params()
        }


# Load saved model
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

        print("  Imputation strategy:",
              getattr(imputer, "strategy", None))

        print("  Number of trees:",
              getattr(estimator, "n_estimators", None))


# 3. Inspect Platt calibrators
print("\n========== CALIBRATOR DETAILS ==========")

print("Number of calibrators:", len(model["calibrators"]))

for target, calibrator in model["calibrators"].items():

    print(f"\nTarget: {target}")
    print("Calibrator:", type(calibrator).__name__)
    print("Attributes:", list(vars(calibrator).keys()))

    for key, value in calibrator.get_details().items():
        print(f"{key}: {value}")


print("\n========== INSPECTION COMPLETED ==========")