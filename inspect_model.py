import joblib

model = joblib.load("nacc_multilabel_best.joblib")

print("Model type:", type(model))

if isinstance(model, dict):
    print("Available keys:", list(model.keys()))
else:
    print("Model class:", type(model).__name__)
    print("Supports prediction:", hasattr(model, "predict"))
    print("Supports probability:", hasattr(model, "predict_proba"))

    print("Number of features:",
          getattr(model, "n_features_in_", None))

    print("Feature names:",
          getattr(model, "feature_names_in_", None))

    print("Classes:",
          getattr(model, "classes_", None))

    if hasattr(model, "named_steps"):
        print("Pipeline steps:", list(model.named_steps.keys()))