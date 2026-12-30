
from pathlib import Path
import json

import joblib
import numpy as np

from app.prediction.service import get_model_bundle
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
    "models/disease_prediction_dropout_experiment/final_test_results.json"
)

SEED = 20261230

# These thresholds were selected using validation data.
# Do not change them after looking at test results.
FIXED_THRESHOLDS = {
    0.25: None,
    0.50: 0.93,
    0.75: 0.86,
}


def make_masked_copy(X, keep_rate, rng):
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
    confidence = scores.max(axis=1)
    accepted = confidence >= threshold

    top3_indices = np.argpartition(
        scores,
        -3,
        axis=1,
    )[:, -3:]

    top3_correct = np.any(
        classes[top3_indices] == y[:, None],
        axis=1,
    )

    accepted_count = int(accepted.sum())

    return {
        "threshold": float(threshold),
        "coverage": float(accepted.mean()),
        "accepted_samples": accepted_count,
        "selective_top1": (
            float(np.mean(predictions[accepted] == y[accepted]))
            if accepted_count
            else None
        ),
        "selective_top3": (
            float(np.mean(top3_correct[accepted]))
            if accepted_count
            else None
        ),
    }


def main():
    if not DATASET.is_file():
        raise FileNotFoundError(DATASET)

    if not CANDIDATE_PATH.is_file():
        raise FileNotFoundError(CANDIDATE_PATH)

    print("Loading active model...")
    active = get_model_bundle()

    print("Loading dropout candidate...")
    candidate = joblib.load(CANDIDATE_PATH)

    if tuple(candidate.classes_) != active.class_labels:
        raise RuntimeError(
            "Candidate and active model disease classes do not match."
        )

    print("Preparing original test split...")
    cleaned = inspect_and_clean(DATASET)

    (
        _,
        _,
        X_test,
        _,
        _,
        y_test,
    ) = split_dataset(cleaned["X"], cleaned["y"])

    X_test = np.asarray(X_test, dtype=np.float32)
    y_test = np.asarray(y_test)

    print(f"Untouched test samples: {len(X_test)}")

    rng = np.random.default_rng(SEED)

    results = {
        "test_samples": int(len(X_test)),
        "disease_classes": int(len(candidate.classes_)),
        "thresholds_fixed_before_test": {
            str(rate): threshold
            for rate, threshold in FIXED_THRESHOLDS.items()
        },
        "retention_levels": {},
        "note": (
            "One-time test evaluation. Test results must not be "
            "used to tune thresholds or retrain the candidate."
        ),
    }

    for rate, threshold in FIXED_THRESHOLDS.items():
        print(f"\nEvaluating {rate:.0%} symptom retention...")

        Z = make_masked_copy(
            X_test,
            rate,
            rng,
        )

        level = {
            "average_symptoms": float(Z.sum(axis=1).mean()),
            "current_model": evaluate(
                active.pipeline,
                Z,
                y_test,
                active.abstention_threshold,
            ),
        }

        if threshold is None:
            level["dropout_candidate"] = None
            level["candidate_status"] = (
                "Not evaluated: no qualifying threshold "
                "was selected on validation data."
            )
        else:
            level["dropout_candidate"] = evaluate(
                candidate,
                Z,
                y_test,
                threshold,
            )
            level["candidate_status"] = (
                "Evaluated using the threshold fixed from validation."
            )

        results["retention_levels"][str(rate)] = level

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print("\nFINAL TEST RESULTS")
    print(json.dumps(results, indent=2))

    print("\nResults saved to:")
    print(OUTPUT_PATH)

    print("\nActive model was not modified.")
    print("Candidate model was not modified.")
    print("No training was performed.")


if __name__ == "__main__":
    main()
