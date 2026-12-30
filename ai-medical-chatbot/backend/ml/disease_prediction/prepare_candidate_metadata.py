
from pathlib import Path
import hashlib
import json
import joblib

BASE = Path("models/disease_prediction")
EXPERIMENT = Path("models/disease_prediction_dropout_experiment")

def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    active_metadata = json.loads(
        (BASE / "model_metadata.json").read_text()
    )

    gate = json.loads(
        (EXPERIMENT / "candidate_gate_results.json").read_text()
    )

    global_results = json.loads(
        (EXPERIMENT / "global_threshold_results.json").read_text()
    )

    candidate = EXPERIMENT / "candidate_pipeline.joblib"
    pipeline = joblib.load(candidate)

    threshold = 0.93

    # Verify candidate compatibility.
    if len(pipeline.classes_) != len(active_metadata["class_labels"]):
        raise RuntimeError("Disease class count mismatch.")

    if list(pipeline.classes_) != active_metadata["class_labels"]:
        raise RuntimeError("Disease class labels mismatch.")

    if pipeline.named_steps["constant_features"].n_features_in_ != len(
        active_metadata["input_feature_names"]
    ):
        raise RuntimeError("Input feature count mismatch.")

    if int(pipeline.named_steps["constant_features"].get_support().sum()) != len(
        active_metadata["active_feature_names"]
    ):
        raise RuntimeError("Active feature count mismatch.")

    selected = [
        name
        for name, keep in zip(
            active_metadata["input_feature_names"],
            pipeline.named_steps["constant_features"].get_support(),
        )
        if keep
    ]

    if selected != active_metadata["active_feature_names"]:
        raise RuntimeError("Active feature names mismatch.")

    # Check validation gates.
    criteria = active_metadata["validation_criteria"]

    if gate["macro_f1"] < criteria["minimum_macro_f1"]:
        raise RuntimeError("Macro-F1 validation gate failed.")

    if gate["balanced_accuracy"] < criteria["minimum_balanced_accuracy"]:
        raise RuntimeError("Balanced accuracy validation gate failed.")

    if gate["convergence_warnings"]:
        raise RuntimeError("Candidate has convergence warnings.")

    # Verify global threshold meets target at both retention levels.
    for retention in ("0.5", "0.75"):
        result = global_results["thresholds"][retention]["0.93"]
        if not result["meets_target"]:
            raise RuntimeError(
                f"Threshold 0.93 failed at retention {retention}."
            )

    metadata = dict(active_metadata)

    metadata["model_name"] = "CareAI dropout candidate"
    metadata["algorithm"] = (
        "Logistic Regression with symptom-dropout augmentation"
    )
    metadata["artifact_sha256"] = sha256(candidate)
    metadata["metrics_file"] = "candidate_gate_results.json"

    # Do not copy the active model's old abstention metrics.
    metadata["abstention"] = {
        "score_threshold": threshold,
        "threshold_selection_basis": (
            "Global validation threshold; 99% target met "
            "at 50% and 75% symptom retention."
        ),
        "validation_masked_scenarios": {
            retention: global_results["thresholds"][retention]["0.93"]
            for retention in ("0.5", "0.75")
        },
    }

    metadata["candidate_validation"] = {
        "samples": gate["validation_samples"],
        "macro_f1": gate["macro_f1"],
        "balanced_accuracy": gate["balanced_accuracy"],
        "convergence_warnings": gate["convergence_warnings"],
    }

    metadata["validation_criteria_met"] = True

    metadata["candidate_status"] = (
        "Experiment only; not yet promoted to active model."
    )

    output = EXPERIMENT / "candidate_metadata.json"
    output.write_text(json.dumps(metadata, indent=2))

    print("Candidate metadata prepared successfully.")
    print("Threshold:", threshold)
    print("Artifact SHA256:", metadata["artifact_sha256"])
    print("Saved to:", output)
    print("Active model files were not modified.")


if __name__ == "__main__":
    main()
