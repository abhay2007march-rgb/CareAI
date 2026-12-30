
from pathlib import Path
import shutil
import tempfile

from app.prediction.service import load_model_bundle, predict

SOURCE = Path("models/disease_prediction_dropout_experiment")


def main():
    temp_dir = Path(tempfile.mkdtemp())

    try:
        shutil.copy2(
            SOURCE / "candidate_pipeline.joblib",
            temp_dir / "disease_pipeline.joblib",
        )

        shutil.copy2(
            SOURCE / "candidate_metadata.json",
            temp_dir / "model_metadata.json",
        )

        bundle = load_model_bundle(temp_dir)

        tests = [
            ["hip pain", "low back pain", "elbow pain", "paresthesia"],
            ["chest pain"],
            ["nonsense symptom"],
            [],
        ]

        for symptoms in tests:
            print("\nSymptoms:", symptoms)

            try:
                result = predict(bundle, symptoms)
                print("Result:", result)
            except Exception as exc:
                print("Handled:", type(exc).__name__, str(exc))

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
