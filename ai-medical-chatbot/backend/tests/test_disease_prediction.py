import hashlib
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.main import app
from app.auth.router import get_current_user
from app.prediction.service import ModelBundle, ModelUnavailable, load_model_bundle
from ml.disease_prediction.train_disease_model import inspect_and_clean


def make_text_pdf(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)

    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })

    font_ref = writer._add_object(font)

    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): font_ref
        })
    })

    stream = DecodedStreamObject()
    escaped = (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )

    stream.set_data(
        f"BT /F1 12 Tf 20 220 Td ({escaped}) Tj ET".encode("ascii")
    )

    page[NameObject("/Contents")] = writer._add_object(stream)

    output = BytesIO()
    writer.write(output)

    return output.getvalue()


class FakePipeline:
    classes_ = np.array([
        "condition alpha",
        "condition beta",
        "condition gamma",
    ])

    def __init__(self, scores):
        self.scores = np.asarray(scores, dtype=float)

    def predict_proba(self, _row):
        return self.scores


def make_bundle(scores=None, threshold=0.5, conflict_hashes=None):
    metadata = {
        "cleaning": {
            "conflicting_pattern_sha256": conflict_hashes or []
        }
    }

    return ModelBundle(
        pipeline=FakePipeline(scores or [[0.82, 0.12, 0.06]]),
        input_feature_names=("fever", "cough"),
        active_feature_names=("fever", "cough"),
        class_labels=(
            "condition alpha",
            "condition beta",
            "condition gamma",
        ),
        abstention_threshold=threshold,
        metadata=metadata,
    )


class DiseasePredictionApiTests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

        # Authenticated test user.
        app.dependency_overrides[get_current_user] = lambda: {
            "id": "careai-test-user",
            "email": "test@example.com",
        }

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_protected_endpoints_reject_unauthenticated_requests(self):
        # Remove the test user's authentication override.
        app.dependency_overrides.clear()

        chat_response = self.client.post(
            "/api/chat",
            json={
                "message": "Hello CareAI",
                "history": [],
            },
        )

        upload_response = self.client.post(
            "/api/documents",
            files={
                "file": (
                    "test.pdf",
                    make_text_pdf("CareAI authentication test"),
                    "application/pdf",
                )
            },
        )

        prediction_response = self.client.post(
            "/api/predictions/disease",
            json={"symptoms": ["fever"]},
        )

        self.assertEqual(chat_response.status_code, 401)
        self.assertEqual(upload_response.status_code, 401)
        self.assertEqual(prediction_response.status_code, 401)

    def test_valid_input_returns_ranked_matches_without_scores(self):
        with patch(
            "app.prediction.router.get_model_bundle",
            return_value=make_bundle(),
        ):
            response = self.client.post(
                "/api/predictions/disease",
                json={"symptoms": ["fever"]},
            )

        self.assertEqual(response.status_code, 200)

        payload = response.json()

        self.assertEqual(payload["status"], "matched")
        self.assertEqual(payload["possible_matches"][0]["rank"], 1)
        self.assertNotIn("score", payload["possible_matches"][0])
        self.assertNotIn("probability", payload["possible_matches"][0])
        self.assertTrue(payload["educational_only"])

    def test_empty_and_unknown_symptoms_are_rejected(self):
        with patch(
            "app.prediction.router.get_model_bundle",
            return_value=make_bundle(),
        ):
            empty = self.client.post(
                "/api/predictions/disease",
                json={"symptoms": []},
            )

            unknown = self.client.post(
                "/api/predictions/disease",
                json={"symptoms": ["not a feature"]},
            )

        self.assertEqual(empty.status_code, 422)
        self.assertEqual(unknown.status_code, 422)

    def test_uncertain_input_abstains(self):
        bundle = make_bundle(
            scores=[[0.49, 0.31, 0.20]],
            threshold=0.5,
        )

        with patch(
            "app.prediction.router.get_model_bundle",
            return_value=bundle,
        ):
            response = self.client.post(
                "/api/predictions/disease",
                json={"symptoms": ["cough"]},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "abstained")
        self.assertEqual(response.json()["possible_matches"], [])

    def test_conflicting_training_pattern_abstains(self):
        packed = np.packbits(
            np.asarray([1, 0], dtype=np.uint8),
            bitorder="little",
        ).tobytes()

        conflict = hashlib.sha256(packed).hexdigest()
        bundle = make_bundle(conflict_hashes=[conflict])

        with patch(
            "app.prediction.router.get_model_bundle",
            return_value=bundle,
        ):
            response = self.client.post(
                "/api/predictions/disease",
                json={"symptoms": ["fever"]},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "abstained")

    def test_missing_model_is_reported_without_server_error(self):
        with patch(
            "app.prediction.router.get_model_bundle",
            side_effect=ModelUnavailable("internal path omitted"),
        ):
            info = self.client.get(
                "/api/predictions/disease/info"
            )

            response = self.client.post(
                "/api/predictions/disease",
                json={"symptoms": ["fever"]},
            )

        self.assertFalse(info.json()["available"])
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("internal path omitted", response.text)

    def test_artifact_loader_handles_missing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ModelUnavailable):
                load_model_bundle(Path(directory))

    def test_cleaning_report_reconciles_conflict_and_duplicate_counts(self):
        feature_names = [
            f"symptom_{index}"
            for index in range(377)
        ]

        rows = []

        for disease, offset in (
            ("alpha", 0),
            ("beta", 60),
        ):
            for index in range(60):
                row = {
                    name: 0
                    for name in feature_names
                }

                row[feature_names[offset + index]] = 1

                rows.append({
                    "diseases": disease,
                    **row,
                })

        conflict = {
            name: 0
            for name in feature_names
        }

        conflict[feature_names[120]] = 1

        rows.extend(
            {
                "diseases": disease,
                **conflict,
            }
            for disease in (
                "alpha",
                "alpha",
                "beta",
                "beta",
            )
        )

        frame = pd.DataFrame(
            rows,
            columns=["diseases", *feature_names],
        )

        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "synthetic.csv"

            frame.to_csv(dataset, index=False)

            report = inspect_and_clean(dataset)

        self.assertEqual(report["raw_rows"], 124)

        self.assertEqual(
            report["unique_labeled_pattern_disease_pairs"],
            122,
        )

        self.assertEqual(
            report["duplicate_rows_in_conflicting_patterns"],
            2,
        )

        self.assertEqual(
            report["rows_after_conflicting_pattern_removal"],
            120,
        )

        self.assertEqual(
            report["rows_after_conflict_removal_and_exact_deduplication"],
            120,
        )

        self.assertEqual(report["retained_rows"], 120)

    def test_existing_pdf_upload_and_rag_indexing_still_work(self):
        from app import main as main_module
        from app.rag import DOCUMENT_CHUNKS, retrieve

        user_id = "careai-test-user"

        original_chunks = {
            key: list(value)
            for key, value in DOCUMENT_CHUNKS.items()
        }

        DOCUMENT_CHUNKS.clear()

        try:
            with tempfile.TemporaryDirectory() as directory:
                with patch.object(
                    main_module,
                    "DATA_DIR",
                    Path(directory),
                ):
                    response = self.client.post(
                        "/api/documents",
                        files={
                            "file": (
                                "rag-check.pdf",
                                make_text_pdf(
                                    "CareAI hydration RAG regression phrase"
                                ),
                                "application/pdf",
                            )
                        },
                    )

            self.assertEqual(response.status_code, 200, response.text)

            self.assertGreater(
                response.json()["chunks_indexed"],
                0,
            )

            matches = retrieve(
                "hydration regression phrase",
                user_id,
            )

            self.assertTrue(matches)

            self.assertIn(
                "hydration RAG regression",
                matches[0]["text"],
            )

            # Verify that another user cannot retrieve this PDF.
            other_user_matches = retrieve(
                "hydration regression phrase",
                "another-test-user",
            )

            self.assertFalse(other_user_matches)

        finally:
            DOCUMENT_CHUNKS.clear()
            DOCUMENT_CHUNKS.update(original_chunks)


if __name__ == "__main__":
    unittest.main()