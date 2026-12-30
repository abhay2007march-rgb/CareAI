
from pathlib import Path
import json
import warnings

import joblib
import numpy as np

from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_selection import VarianceThreshold
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.prediction.service import get_model_bundle
from ml.disease_prediction.train_disease_model import (
    inspect_and_clean,
    split_dataset,
)


DATASET = Path(
    r"C:\Users\ABHAY\Downloads\Disease and symptoms dataset.csv"
)

OUTPUT = Path("models/disease_prediction_dropout_experiment")

SEED = 20261230


def make_masked_copy(X, keep_rate, rng):
    active = X > 0
    mask = rng.random(X.shape) < keep_rate
    result = X * mask

    empty_rows = np.flatnonzero(
        (active.sum(axis=1) > 0)
        & (result.sum(axis=1) == 0)
    )

    for row in empty_rows:
        choices = np.flatnonzero(active[row])
        selected = rng.choice(choices)
        result[row, selected] = X[row, selected]

    return result


def evaluate(model, X, y, threshold):
    scores = model.predict_proba(X)
    labels = np.asarray(model.classes_)

    predictions = labels[np.argmax(scores, axis=1)]
    accepted = scores.max(axis=1) >= threshold

    top3_indices = np.argpartition(
        scores, -3, axis=1
    )[:, -3:]

    top3_correct = np.any(
        labels[top3_indices] == y[:, None],
        axis=1,
    )

    return {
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
    }


def main():
    if not DATASET.is_file():
        raise FileNotFoundError(DATASET)

    print("Loading current active model...")
    active = get_model_bundle()

    print("Cleaning dataset and creating original split...")
    cleaned = inspect_and_clean(DATASET)

    (
        X_train,
        X_validation,
        _,
        y_train,
        y_validation,
        _,
    ) = split_dataset(
        cleaned["X"],
        cleaned["y"],
    )

    X_train = np.asarray(X_train, dtype=np.float32)
    X_validation = np.asarray(X_validation, dtype=np.float32)

    y_train = np.asarray(y_train)
    y_validation = np.asarray(y_validation)

    rng = np.random.default_rng(SEED)

    print("Creating symptom-dropout training examples...")

    keep_rates = rng.uniform(
        0.25,
        0.90,
        size=(len(X_train), 1),
    )

    masks = rng.random(X_train.shape) < keep_rates
    X_masked = X_train * masks

    empty_rows = np.flatnonzero(
        (X_train.sum(axis=1) > 0)
        & (X_masked.sum(axis=1) == 0)
    )

    for row in empty_rows:
        choices = np.flatnonzero(X_train[row] > 0)
        selected = rng.choice(choices)
        X_masked[row, selected] = X_train[row, selected]

    X_augmented = np.vstack([
        X_train,
        X_masked,
    ])

    y_augmented = np.concatenate([
        y_train,
        y_train,
    ])

    print("Training separate experimental model...")

    candidate = Pipeline([
        (
            "constant_features",
            VarianceThreshold(threshold=0.0),
        ),
        (
            "classifier",
            LogisticRegression(
                class_weight="balanced",
                solver="lbfgs",
                max_iter=150,
                tol=1e-3,
                random_state=SEED,
            ),
        ),
    ])

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        candidate.fit(X_augmented, y_augmented)

    convergence_warnings = [
        str(w.message)
        for w in caught
        if issubclass(w.category, ConvergenceWarning)
    ]

    results = {
        "training_samples_original": int(len(X_train)),
        "training_samples_augmented": int(len(X_augmented)),
        "disease_classes": int(len(candidate.classes_)),
        "convergence_warnings": convergence_warnings,
        "threshold": float(active.abstention_threshold),
        "validation": {},
    }

    print("Comparing models on identical masked validation data...")

    for rate in (0.25, 0.50, 0.75):
        Z = make_masked_copy(
            X_validation,
            rate,
            rng,
        )

        results["validation"][str(rate)] = {
            "average_symptoms": float(Z.sum(axis=1).mean()),
            "current_model": evaluate(
                active.pipeline,
                Z,
                y_validation,
                active.abstention_threshold,
            ),
            "dropout_candidate": evaluate(
                candidate,
                Z,
                y_validation,
                active.abstention_threshold,
            ),
        }

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(
        candidate,
        OUTPUT / "candidate_pipeline.joblib",
        compress=3,
    )

    (OUTPUT / "experiment_metrics.json").write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print("\nEXPERIMENT RESULTS")
    print(json.dumps(results, indent=2))

    print("\nCandidate saved separately.")
    print("The active model was not modified.")
    print("The test set was not used.")


if __name__ == "__main__":
    main()
