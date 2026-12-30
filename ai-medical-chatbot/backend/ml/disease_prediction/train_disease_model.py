
from __future__ import annotations

import argparse
import hashlib
import json
import warnings
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_selection import VarianceThreshold
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    top_k_accuracy_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


MIN_CLASS_PATTERNS = 60
TRAIN_FRACTION = 0.70
VALIDATION_FRACTION = 0.15
TEST_FRACTION = 0.15
RANDOM_STATE = 20261209

MIN_VALIDATION_MACRO_F1 = 0.50
MIN_VALIDATION_BALANCED_ACCURACY = 0.50

MIN_ABSTENTION_SELECTIVE_ACCURACY = 0.99
MIN_ABSTENTION_COVERAGE = 0.10
MIN_ABSTENTION_VALIDATION_SAMPLES = 1000

DATASET_TITLE = "Disease and symptoms dataset 2023"
DATASET_AUTHOR = "Bran Stark"
DATASET_DOI = "10.17632/2cxccsxydc.1"
DATASET_URL = "https://data.mendeley.com/datasets/2cxccsxydc/1"
DATASET_LICENSE = "CC BY 4.0"


def _packed_patterns(features: np.ndarray) -> list[bytes]:
    return [
        row.tobytes()
        for row in np.packbits(features, axis=1, bitorder="little")
    ]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect_and_clean(
    dataset_path: Path,
    chunk_size: int = 4096,
) -> dict[str, Any]:

    header = pd.read_csv(dataset_path, nrows=0)

    if "diseases" not in header.columns:
        raise ValueError("Expected the disease label column 'diseases'.")

    feature_names = [
        name for name in header.columns if name != "diseases"
    ]

    if (
        len(feature_names) != 377
        or len(set(header.columns)) != len(header.columns)
    ):
        raise ValueError(
            "Dataset schema differs from the inspected 377-feature schema."
        )

    first_label_by_pattern: dict[bytes, str] = {}
    conflicting_patterns: set[bytes] = set()
    unique_labeled_rows: set[tuple[bytes, str]] = set()

    labels_per_pattern: Counter[bytes] = Counter()
    pattern_row_counts: Counter[bytes] = Counter()

    raw_rows = 0
    missing_cells = 0

    all_diseases: set[str] = set()
    label_variants: dict[str, set[str]] = defaultdict(set)

    for frame in pd.read_csv(
        dataset_path,
        chunksize=chunk_size,
        low_memory=False,
    ):
        raw_rows += len(frame)
        missing_cells += int(frame.isna().sum().sum())

        if frame.isna().any().any():
            raise ValueError(
                "Dataset contains missing values; refusing silent imputation."
            )

        raw_labels = frame["diseases"].astype(str)
        all_diseases.update(raw_labels.unique().tolist())

        clean_labels = raw_labels.str.strip()

        if (raw_labels != clean_labels).any():
            raise ValueError(
                "Disease labels contain whitespace variants; "
                "review before training."
            )

        for raw in raw_labels.unique():
            label_variants[raw.strip().casefold()].add(raw)

        values = frame[feature_names].to_numpy()

        if not np.isin(values, (0, 1)).all():
            raise ValueError(
                "Symptom features must contain only binary 0/1 values."
            )

        values = values.astype(np.uint8, copy=False)
        patterns = _packed_patterns(values)

        for pattern, disease in zip(patterns, raw_labels):
            pattern_row_counts[pattern] += 1

            existing = first_label_by_pattern.setdefault(
                pattern, disease
            )

            if existing != disease:
                conflicting_patterns.add(pattern)

            labeled_pattern = (pattern, disease)

            if labeled_pattern not in unique_labeled_rows:
                unique_labeled_rows.add(labeled_pattern)
                labels_per_pattern[pattern] += 1

    if missing_cells:
        raise ValueError("Dataset contains missing cells.")

    variants = {
        key: sorted(values)
        for key, values in label_variants.items()
        if len(values) > 1
    }

    if variants:
        raise ValueError(
            "Disease labels contain case/normalization variants; "
            "review before training."
        )

    clean_support = Counter(
        disease
        for pattern, disease in first_label_by_pattern.items()
        if pattern not in conflicting_patterns
    )

    eligible_labels = {
        disease
        for disease, support in clean_support.items()
        if support >= MIN_CLASS_PATTERNS
    }

    if len(eligible_labels) < 2:
        raise ValueError(
            "Too few disease classes meet the minimum support policy."
        )

    conflicting_duplicate_rows = sum(
        pattern_row_counts[pattern] - labels_per_pattern[pattern]
        for pattern in conflicting_patterns
    )

    X_rows: list[np.ndarray] = []
    y_rows: list[str] = []
    retained_patterns: set[bytes] = set()

    for frame in pd.read_csv(
        dataset_path,
        chunksize=chunk_size,
        low_memory=False,
    ):
        values = frame[feature_names].to_numpy(
            dtype=np.uint8,
            copy=False,
        )

        patterns = _packed_patterns(values)

        for row, pattern, disease in zip(
            values,
            patterns,
            frame["diseases"].astype(str),
        ):
            if (
                pattern in conflicting_patterns
                or disease not in eligible_labels
                or pattern in retained_patterns
            ):
                continue

            retained_patterns.add(pattern)
            X_rows.append(row.copy())
            y_rows.append(disease)

    X = np.asarray(X_rows, dtype=np.uint8)
    y = np.asarray(y_rows, dtype=str)

    counts = Counter(y_rows)

    if (
        set(counts) != eligible_labels
        or min(counts.values()) < MIN_CLASS_PATTERNS
    ):
        raise ValueError(
            "Cleaned class support did not satisfy the declared policy."
        )

    return {
        "X": X,
        "y": y,
        "input_feature_names": feature_names,
        "raw_rows": raw_rows,
        "raw_unique_patterns": len(first_label_by_pattern),
        "unique_labeled_pattern_disease_pairs": len(unique_labeled_rows),
        "conflicting_patterns_removed": len(conflicting_patterns),
        "conflicting_rows_removed": sum(
            pattern_row_counts[p] for p in conflicting_patterns
        ),
        "duplicate_rows_in_conflicting_patterns": conflicting_duplicate_rows,
        "rows_after_conflicting_pattern_removal": raw_rows - sum(
            pattern_row_counts[p] for p in conflicting_patterns
        ),
        "rows_after_conflict_removal_and_exact_deduplication": (
            len(unique_labeled_rows)
            - sum(
                labels_per_pattern[pattern]
                for pattern in conflicting_patterns
            )
        ),
        "conflicting_pattern_sha256": sorted(
            hashlib.sha256(pattern).hexdigest()
            for pattern in conflicting_patterns
        ),
        "exact_duplicate_rows_removed": (
            raw_rows - len(unique_labeled_rows)
        ),
        "unambiguous_unique_patterns": sum(
            pattern not in conflicting_patterns
            for pattern in first_label_by_pattern
        ),
        "classes_without_unambiguous_patterns": len(
            all_diseases - set(clean_support)
        ),
        "classes_excluded_below_minimum_support": (
            len(clean_support) - len(eligible_labels)
        ),
        "classes_retained": len(eligible_labels),
        "retained_rows": len(y_rows),
        "class_support": dict(sorted(counts.items())),
    }


def split_dataset(
    X: np.ndarray,
    y: np.ndarray,
    seed: int = RANDOM_STATE,
):
    X_train, X_remaining, y_train, y_remaining = train_test_split(
        X,
        y,
        test_size=1.0 - TRAIN_FRACTION,
        random_state=seed,
        stratify=y,
    )

    X_validation, X_test, y_validation, y_test = train_test_split(
        X_remaining,
        y_remaining,
        test_size=0.5,
        random_state=seed,
        stratify=y_remaining,
    )

    if not np.isclose(
        len(X_train) / len(X)
        + len(X_validation) / len(X)
        + len(X_test) / len(X),
        1.0,
    ):
        raise RuntimeError("Split proportions do not sum to one.")

    return (
        X_train,
        X_validation,
        X_test,
        y_train,
        y_validation,
        y_test,
    )


def _metrics(
    y_true,
    predicted,
    scores,
    class_labels,
) -> dict[str, Any]:

    report = classification_report(
        y_true,
        predicted,
        labels=class_labels,
        output_dict=True,
        zero_division=0,
    )

    return {
        "macro_f1": float(
            f1_score(
                y_true,
                predicted,
                labels=class_labels,
                average="macro",
                zero_division=0,
            )
        ),
        "balanced_accuracy": float(
            balanced_accuracy_score(y_true, predicted)
        ),
        "top_3_accuracy": float(
            top_k_accuracy_score(
                y_true,
                scores,
                k=3,
                labels=class_labels,
            )
        ),
        "per_class_precision_recall": {
            label: {
                "precision": float(report[label]["precision"]),
                "recall": float(report[label]["recall"]),
                "support": int(report[label]["support"]),
            }
            for label in class_labels
        },
        "confusion_matrix": confusion_matrix(
            y_true,
            predicted,
            labels=class_labels,
        ).tolist(),
    }


def _select_abstention_threshold(
    y_true,
    scores,
    class_labels,
) -> dict[str, Any] | None:

    confidence = scores.max(axis=1)

    predictions = np.asarray(class_labels)[
        scores.argmax(axis=1)
    ]

    best_threshold = None

    for threshold in np.unique(confidence):
        accepted = confidence >= threshold
        accepted_count = int(accepted.sum())
        coverage = float(accepted.mean())

        selective_accuracy = float(
            np.mean(predictions[accepted] == y_true[accepted])
        )

        if (
            accepted_count >= MIN_ABSTENTION_VALIDATION_SAMPLES
            and coverage >= MIN_ABSTENTION_COVERAGE
            and selective_accuracy >= MIN_ABSTENTION_SELECTIVE_ACCURACY
        ):
            candidate = {
                "score_threshold": float(threshold),
                "validation_selective_accuracy": selective_accuracy,
                "validation_coverage": coverage,
                "validation_accepted_samples": accepted_count,
                "minimum_selective_accuracy": (
                    MIN_ABSTENTION_SELECTIVE_ACCURACY
                ),
                "minimum_coverage": MIN_ABSTENTION_COVERAGE,
                "minimum_validation_samples": (
                    MIN_ABSTENTION_VALIDATION_SAMPLES
                ),
            }

            if (
                best_threshold is None
                or coverage > best_threshold["validation_coverage"]
            ):
                best_threshold = candidate

    return best_threshold


def train(
    dataset_path: Path,
    output_dir: Path,
) -> dict[str, Any]:

    dataset_path = dataset_path.resolve()

    if not dataset_path.is_file():
        raise FileNotFoundError(
            f"Dataset not found: {dataset_path}"
        )

    cleaned = inspect_and_clean(dataset_path)

    (
        X_train,
        X_validation,
        X_test,
        y_train,
        y_validation,
        y_test,
    ) = split_dataset(
        cleaned["X"],
        cleaned["y"],
    )

    class_labels = sorted(set(cleaned["y"].tolist()))

    # Verify that identical symptom vectors do not cross partitions.
    def row_keys(matrix):
        return set(_packed_patterns(matrix))

    train_patterns = row_keys(X_train)
    validation_patterns = row_keys(X_validation)
    test_patterns = row_keys(X_test)

    if (
        train_patterns & validation_patterns
        or train_patterns & test_patterns
        or validation_patterns & test_patterns
    ):
        raise RuntimeError(
            "Identical symptom vectors crossed train/validation/test partitions."
        )

    pipeline = Pipeline([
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
                random_state=RANDOM_STATE,
            ),
        ),
    ])

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        pipeline.fit(X_train, y_train)

    convergence_warnings = [
        str(w.message)
        for w in caught
        if issubclass(w.category, ConvergenceWarning)
    ]

    validation_scores = pipeline.predict_proba(X_validation)

    validation_predictions = pipeline.classes_[
        validation_scores.argmax(axis=1)
    ]

    validation_metrics = _metrics(
        y_validation,
        validation_predictions,
        validation_scores,
        class_labels,
    )

    abstention = _select_abstention_threshold(
        y_validation,
        validation_scores,
        list(pipeline.classes_),
    )

    test_scores = pipeline.predict_proba(X_test)

    test_predictions = pipeline.classes_[
        test_scores.argmax(axis=1)
    ]

    test_metrics = _metrics(
        y_test,
        test_predictions,
        test_scores,
        class_labels,
    )

    if abstention:
        accepted = (
            test_scores.max(axis=1)
            >= abstention["score_threshold"]
        )

        abstention["test_coverage"] = float(accepted.mean())

        abstention["test_selective_accuracy"] = (
            float(
                np.mean(test_predictions[accepted] == y_test[accepted])
            )
            if accepted.any()
            else None
        )

    validation_criteria = {
        "minimum_macro_f1": MIN_VALIDATION_MACRO_F1,
        "minimum_balanced_accuracy": (
            MIN_VALIDATION_BALANCED_ACCURACY
        ),
        "abstention_threshold_selected": abstention is not None,
        "converged_without_warning": not convergence_warnings,
    }

    criteria_met = (
        validation_metrics["macro_f1"] >= MIN_VALIDATION_MACRO_F1
        and validation_metrics["balanced_accuracy"]
        >= MIN_VALIDATION_BALANCED_ACCURACY
        and abstention is not None
        and not convergence_warnings
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    artifact_path = output_dir / "disease_pipeline.joblib"
    metadata_path = output_dir / "model_metadata.json"
    feature_path = output_dir / "feature_names.json"
    labels_path = output_dir / "class_labels.json"

    selector = pipeline.named_steps["constant_features"]

    active_features = [
        name
        for name, keep in zip(
            cleaned["input_feature_names"],
            selector.get_support(),
        )
        if keep
    ]

    # Evaluation results are always saved, even when validation fails.
    metrics = {
        "validation": validation_metrics,
        "test": test_metrics,
        "abstention": abstention,
        "validation_criteria": validation_criteria,
        "validation_criteria_met": criteria_met,
        "convergence_warnings": convergence_warnings,
        "split_sizes": {
            "train": len(y_train),
            "validation": len(y_validation),
            "test": len(y_test),
        },
    }

    metrics_path = output_dir / "evaluation_metrics.json"

    metrics_path.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Never leave an old model available after a failed validation run.
    if not criteria_met:
        for path in (
            artifact_path,
            metadata_path,
            feature_path,
            labels_path,
        ):
            path.unlink(missing_ok=True)

        artifact_saved = False
        artifact_hash = None

    else:
        # Save the model only after all validation gates pass.
        joblib.dump(pipeline, artifact_path, compress=3)

        artifact_saved = True
        artifact_hash = _sha256(artifact_path)

    metadata = {
        "model_name": (
            "Binary symptom Multiclass Logistic Regression"
        ),
        "algorithm": (
            "scikit-learn LogisticRegression("
            "solver=lbfgs, class_weight=balanced)"
        ),
        "sklearn_version": sklearn.__version__,
        "pandas_version": pd.__version__,
        "dataset": {
            "title": DATASET_TITLE,
            "author": DATASET_AUTHOR,
            "doi": DATASET_DOI,
            "url": DATASET_URL,
            "license": DATASET_LICENSE,
            "synthetic": True,
            "sha256": _sha256(dataset_path),
        },
        "cleaning": {
            "policy": (
                "Remove all symptom patterns associated with multiple "
                "disease labels; collapse each remaining symptom pattern "
                "to one row; retain only labels with at least 60 unique, "
                "unambiguous patterns."
            ),
            "minimum_unique_patterns_per_class": MIN_CLASS_PATTERNS,
            "raw_rows": cleaned["raw_rows"],
            "raw_unique_symptom_patterns": (
                cleaned["raw_unique_patterns"]
            ),
            "conflicting_patterns_removed": (
                cleaned["conflicting_patterns_removed"]
            ),
            "conflicting_rows_removed": (
                cleaned["conflicting_rows_removed"]
            ),
            "conflicting_pattern_sha256": (
                cleaned["conflicting_pattern_sha256"]
            ),
            "exact_duplicate_rows_removed": (
                cleaned["exact_duplicate_rows_removed"]
            ),
            "classes_without_unambiguous_patterns": (
                cleaned["classes_without_unambiguous_patterns"]
            ),
            "classes_excluded_below_minimum_support": (
                cleaned["classes_excluded_below_minimum_support"]
            ),
            "retained_rows": cleaned["retained_rows"],
            "retained_classes": cleaned["classes_retained"],
        },
        "split": {
            "train_fraction": TRAIN_FRACTION,
            "validation_fraction": VALIDATION_FRACTION,
            "test_fraction": TEST_FRACTION,
            "random_state": RANDOM_STATE,
            "duplicate_pattern_leakage": (
                "prevented by collapsing all nonconflicting identical "
                "patterns to one row before stratified split; verified "
                "with packed-vector assertions"
            ),
        },
        "validation_criteria": validation_criteria,
        "validation_criteria_met": criteria_met,
        "abstention": abstention,
        "input_feature_names": cleaned["input_feature_names"],
        "active_feature_names": active_features,
        "class_labels": list(pipeline.classes_),
        "metrics_file": "evaluation_metrics.json",
        "artifact_sha256": artifact_hash,
        "disclaimer": (
            "Educational demonstration using synthetic data. "
            "Not a medical diagnosis."
        ),
    }

    if artifact_saved:
        metadata_path.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        feature_path.write_text(
            json.dumps(
                {
                    "all": metadata["input_feature_names"],
                    "active": active_features,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        labels_path.write_text(
            json.dumps(
                metadata["class_labels"],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    print(json.dumps({
        "output_dir": str(output_dir.resolve()),
        "retained_rows": cleaned["retained_rows"],
        "retained_classes": cleaned["classes_retained"],
        "active_features": len(active_features),
        "split_sizes": metrics["split_sizes"],
        "validation": {
            k: v
            for k, v in validation_metrics.items()
            if k not in (
                "per_class_precision_recall",
                "confusion_matrix",
            )
        },
        "test": {
            k: v
            for k, v in test_metrics.items()
            if k not in (
                "per_class_precision_recall",
                "confusion_matrix",
            )
        },
        "abstention": abstention,
        "validation_criteria_met": criteria_met,
        "model_saved": artifact_saved,
        "convergence_warnings": convergence_warnings,
        "metrics_file": str(metrics_path.resolve()),
    }, ensure_ascii=False))

    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Train the CareAI synthetic-data disease classifier."
        )
    )

    parser.add_argument(
        "--dataset",
        required=True,
        type=Path,
        help="Path to the local Mendeley CSV.",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=(
            Path(__file__).resolve().parents[2]
            / "models"
            / "disease_prediction"
        ),
    )

    args = parser.parse_args()

    train(args.dataset, args.output_dir)


if __name__ == "__main__":
    main()
