from pathlib import Path
import json

import joblib
import numpy as np

from ml.disease_prediction.train_disease_model import (
    inspect_and_clean,
    split_dataset,
)

DATASET = Path(
    r"C:\Users\ABHAY\Downloads\Disease and symptoms dataset.csv"
)

CANDIDATE_PATH = Path(
    "models/disease_prediction_dropout_experiment/candidate_pipeline.joblib"
)

OUTPUT_PATH = Path(
    "models/disease_prediction_dropout_experiment/global_threshold_results.json"
)

SEED = 20261230
TARGET_ACCURACY = 0.99
MIN_COVERAGE = 0.05

# Thresholds are checked on validation data only.
THRESHOLDS = [0.93, 0.95, 0.97, 0.98, 0.99]


def mask_data(X, keep_rate, rng):
    active = X > 0
    mask = rng.random(X.shape) < keep_rate
    Z = X * mask

    empty_rows = np.flatnonzero(
        (active.sum(axis=1) > 0)
        & (Z.sum(axis=1) == 0)
    )

    for row in empty_rows:
        choices = np.flatnonzero(active[row])
        selected = rng.choice(choices)
        Z[row, selected] = X[row, selected]

    return Z


def evaluate(model, X, y, threshold):
    scores = model.predict_proba(X)
    classes = np.asarray(model.classes_)

    predictions = classes[np.argmax(scores, axis=1)]
    accepted = scores.max(axis=1) >= threshold

    count = int(accepted.sum())

    return {
        "threshold": float(threshold),
        "coverage": float(accepted.mean()),
        "accepted_samples": count,
        "selective_top1": (
            float(np.mean(predictions[accepted] == y[accepted]))
            if count else None
        ),
    }


def main():
    if not DATASET.is_file():
        raise FileNotFoundError(DATASET)

    if not CANDIDATE_PATH.is_file():
        raise FileNotFoundError(CANDIDATE_PATH)

    print("Loading candidate...")
    candidate = joblib.load(CANDIDATE_PATH)

    print("Preparing original validation split...")
    cleaned = inspect_and_clean(DATASET)

    (
        _,
        X_validation,
        _,
        _,
        y_validation,
        _,
    ) = split_dataset(cleaned["X"], cleaned["y"])

    X_validation = np.asarray(
        X_validation,
        dtype=np.float32,
    )
    y_validation = np.asarray(y_validation)

    rng = np.random.default_rng(SEED)

    results = {
        "target_accuracy": TARGET_ACCURACY,
        "minimum_coverage": MIN_COVERAGE,
        "thresholds": {},
    }

    for rate in (0.50, 0.75):
        print(f"\nEvaluating {rate:.0%} symptom retention...")

        Z = mask_data(X_validation, rate, rng)

        rate_results = {}

        for threshold in THRESHOLDS:
            metrics = evaluate(
                candidate,
                Z,
                y_validation,
                threshold,
            )

            metrics["meets_target"] = (
                metrics["selective_top1"] is not None
                and metrics["selective_top1"] >= TARGET_ACCURACY
                and metrics["coverage"] >= MIN_COVERAGE
            )

            rate_results[str(threshold)] = metrics

        results["thresholds"][str(rate)] = rate_results

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print("\nGLOBAL THRESHOLD RESULTS")
    print(json.dumps(results, indent=2))

    print("\nSaved to:", OUTPUT_PATH)
    print("No model artifacts were modified.")
    print("The test set was not used.")


if __name__ == "__main__":
    main()