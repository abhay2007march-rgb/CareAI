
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
    "models/disease_prediction_dropout_experiment/calibration_results.json"
)

SEED = 20261231

TARGET_ACCURACY = 0.99
MIN_COVERAGE = 0.05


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


def get_scores(model, X):
    return model.predict_proba(X)


def choose_threshold(scores, y, classes):
    confidence = scores.max(axis=1)
    predictions = classes[np.argmax(scores, axis=1)]

    thresholds = np.unique(
        np.concatenate([
            np.linspace(0.05, 0.99, 95),
            [1.0],
        ])
    )

    best = None

    for threshold in thresholds:
        accepted = confidence >= threshold
        coverage = float(accepted.mean())

        if coverage < MIN_COVERAGE or not accepted.any():
            continue

        accuracy = float(
            np.mean(predictions[accepted] == y[accepted])
        )

        if accuracy < TARGET_ACCURACY:
            continue

        if best is None or coverage > best["coverage"]:
            best = {
                "threshold": float(threshold),
                "coverage": coverage,
                "selective_top1": accuracy,
            }

    return best


def evaluate(model, X, y, threshold):
    scores = get_scores(model, X)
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

    return {
        "threshold": float(threshold),
        "coverage": float(accepted.mean()),
        "selective_top1": (
            float(np.mean(predictions[accepted] == y[accepted]))
            if accepted.any()
            else None
        ),
        "selective_top3": (
            float(np.mean(top3_correct[accepted]))
            if accepted.any()
            else None
        ),
        "accepted_samples": int(accepted.sum()),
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

    print("Preparing validation data...")
    cleaned = inspect_and_clean(DATASET)

    (
        X_train,
        X_validation,
        _,
        y_train,
        y_validation,
        _,
    ) = split_dataset(cleaned["X"], cleaned["y"])

    del X_train, y_train

    X_validation = np.asarray(
        X_validation,
        dtype=np.float32,
    )

    y_validation = np.asarray(y_validation)

    rng = np.random.default_rng(SEED)

    indices = rng.permutation(len(X_validation))
    midpoint = len(indices) // 2

    calibration_indices = indices[:midpoint]
    evaluation_indices = indices[midpoint:]

    X_calibration = X_validation[calibration_indices]
    y_calibration = y_validation[calibration_indices]

    X_evaluation = X_validation[evaluation_indices]
    y_evaluation = y_validation[evaluation_indices]

    results = {
        "calibration_samples": int(len(X_calibration)),
        "evaluation_samples": int(len(X_evaluation)),
        "target_accuracy": TARGET_ACCURACY,
        "minimum_coverage": MIN_COVERAGE,
        "retention_levels": {},
    }

    print("Calibrating and evaluating thresholds...")

    for rate in (0.25, 0.50, 0.75):
        print(f"Processing {rate:.0%} symptom retention...")

        X_cal = mask_data(
            X_calibration,
            rate,
            rng,
        )

        X_eval = mask_data(
            X_evaluation,
            rate,
            rng,
        )

        candidate_cal_scores = get_scores(
            candidate,
            X_cal,
        )

        selected = choose_threshold(
            candidate_cal_scores,
            y_calibration,
            np.asarray(candidate.classes_),
        )

        level_results = {
            "average_symptoms": float(X_eval.sum(axis=1).mean()),
            "candidate_calibrated_threshold": selected,
            "current_model": evaluate(
                active.pipeline,
                X_eval,
                y_evaluation,
                active.abstention_threshold,
            ),
        }

        if selected is not None:
            level_results["dropout_candidate"] = evaluate(
                candidate,
                X_eval,
                y_evaluation,
                selected["threshold"],
            )
        else:
            level_results["dropout_candidate"] = None

        results["retention_levels"][str(rate)] = level_results

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print("\nCALIBRATION RESULTS")
    print(json.dumps(results, indent=2))

    print("\nResults saved to:")
    print(OUTPUT_PATH)

    print("\nNo model artifacts were modified.")
    print("The test set was not used.")


if __name__ == "__main__":
    main()
