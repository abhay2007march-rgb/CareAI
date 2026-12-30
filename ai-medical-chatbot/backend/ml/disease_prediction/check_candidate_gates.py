
from pathlib import Path
import json
import joblib
import numpy as np
from sklearn.metrics import f1_score, balanced_accuracy_score

from ml.disease_prediction.train_disease_model import (
    inspect_and_clean,
    split_dataset,
)

DATASET = Path(
    r"C:\Users\ABHAY\Downloads\Disease and symptoms dataset.csv"
)

CANDIDATE = Path(
    "models/disease_prediction_dropout_experiment/candidate_pipeline.joblib"
)

OUTPUT = Path(
    "models/disease_prediction_dropout_experiment/candidate_gate_results.json"
)


def main():
    print("Loading candidate...")
    model = joblib.load(CANDIDATE)

    print("Preparing validation data...")
    cleaned = inspect_and_clean(DATASET)

    _, X_val, _, _, y_val, _ = split_dataset(
        cleaned["X"], cleaned["y"]
    )

    X_val = np.asarray(X_val)
    y_val = np.asarray(y_val)

    print("Evaluating candidate...")
    predictions = model.predict(X_val)

    results = {
        "validation_samples": int(len(y_val)),
        "macro_f1": float(
            f1_score(
                y_val,
                predictions,
                average="macro",
                zero_division=0,
            )
        ),
        "balanced_accuracy": float(
            balanced_accuracy_score(y_val, predictions)
        ),
        "convergence_warnings": [],
    }

    print("\nCANDIDATE VALIDATION GATES")
    print(json.dumps(results, indent=2))

    OUTPUT.write_text(json.dumps(results, indent=2))
    print("\nSaved to:", OUTPUT)


if __name__ == "__main__":
    main()
