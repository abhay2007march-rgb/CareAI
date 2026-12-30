from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np


MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "disease_prediction"
MODEL_FILE = "disease_pipeline.joblib"
METADATA_FILE = "model_metadata.json"


class ModelUnavailable(Exception):
    """The local trained model is missing or cannot be trusted/loaded."""


class ModelNotReady(Exception):
    """The model did not meet its documented validation gate."""


class UnsupportedSymptoms(Exception):
    """The request contains symptoms outside the trained model's feature set."""


@dataclass(frozen=True)
class ModelBundle:
    pipeline: Any
    input_feature_names: tuple[str, ...]
    active_feature_names: tuple[str, ...]
    class_labels: tuple[str, ...]
    abstention_threshold: float
    metadata: dict[str, Any]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as artifact:
        for block in iter(lambda: artifact.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_model_bundle(model_dir: Path = MODEL_DIR) -> ModelBundle:
    artifact_path = model_dir / MODEL_FILE
    metadata_path = model_dir / METADATA_FILE
    if not artifact_path.is_file() or not metadata_path.is_file():
        raise ModelUnavailable("Disease Prediction model artifacts are not installed.")

    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("artifact_sha256") != _sha256(artifact_path):
            raise ModelUnavailable("Disease Prediction model checksum does not match.")
        if not metadata.get("validation_criteria_met", False):
            raise ModelNotReady("The trained model did not meet validation criteria.")

        # This path is fixed to the locally trained, ignored artifact directory.
        # Never accept model paths or serialized artifacts from API requests.
        pipeline = joblib.load(artifact_path)
        input_features = tuple(metadata["input_feature_names"])
        class_labels = tuple(metadata["class_labels"])
        selector = pipeline.named_steps["constant_features"]
        active_features = tuple(
            name for name, keep in zip(input_features, selector.get_support()) if keep
        )
        threshold = float(metadata["abstention"]["score_threshold"])
        if not input_features or not active_features or not class_labels:
            raise ModelUnavailable("Disease Prediction model metadata is incomplete.")
        if tuple(pipeline.classes_) != class_labels:
            raise ModelUnavailable("Disease Prediction model classes do not match metadata.")
        return ModelBundle(
            pipeline=pipeline,
            input_feature_names=input_features,
            active_feature_names=active_features,
            class_labels=class_labels,
            abstention_threshold=threshold,
            metadata=metadata,
        )
    except (ModelUnavailable, ModelNotReady):
        raise
    except Exception as exc:
        raise ModelUnavailable("Disease Prediction model artifacts are invalid.") from exc


def get_model_bundle() -> ModelBundle:
    # Keep the trusted local artifact loaded once per backend process.
    if not hasattr(get_model_bundle, "_bundle"):
        get_model_bundle._bundle = load_model_bundle()  # type: ignore[attr-defined]
    return get_model_bundle._bundle  # type: ignore[attr-defined]


def predict(bundle: ModelBundle, symptoms: list[str]) -> dict[str, Any]:
    supported = set(bundle.active_feature_names)
    unknown = sorted(set(symptoms) - supported)
    if unknown:
        raise UnsupportedSymptoms

    row = np.zeros((1, len(bundle.input_feature_names)), dtype=np.uint8)
    feature_index = {name: index for index, name in enumerate(bundle.input_feature_names)}
    for symptom in set(symptoms):
        row[0, feature_index[symptom]] = 1

    conflict_hashes = set(
        bundle.metadata.get("cleaning", {}).get("conflicting_pattern_sha256", [])
    )
    pattern_hash = hashlib.sha256(
        np.packbits(row[0], bitorder="little").tobytes()
    ).hexdigest()
    if pattern_hash in conflict_hashes:
        return {
            "status": "abstained",
            "possible_matches": [],
            "message": "This exact symptom pattern had conflicting disease labels in the source data.",
            "educational_only": True,
        }

    scores = bundle.pipeline.predict_proba(row)[0]
    ranking = np.argsort(scores)[::-1]
    if not len(ranking) or float(scores[ranking[0]]) < bundle.abstention_threshold:
        return {
            "status": "abstained",
            "possible_matches": [],
            "message": "This symptom selection is not sufficiently supported by the educational model.",
            "educational_only": True,
        }

    return {
        "status": "matched",
        "possible_matches": [
            {"rank": rank + 1, "disease": bundle.class_labels[int(index)]}
            for rank, index in enumerate(ranking[:3])
        ],
        "message": "Possible model matches for educational exploration only.",
        "educational_only": True,
    }
