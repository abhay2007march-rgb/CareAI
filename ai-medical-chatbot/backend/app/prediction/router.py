from fastapi import APIRouter, HTTPException, Depends

from app.prediction.schemas import (
    DiseasePredictionRequest,
    DiseasePredictionResponse,
)
from app.prediction.service import (
    ModelNotReady,
    ModelUnavailable,
    UnsupportedSymptoms,
    get_model_bundle,
    predict,
)
from app.auth.router import get_current_user


router = APIRouter(
    prefix="/api/predictions",
    tags=["disease-prediction"],
)

DISCLAIMER = (
    "Educational demonstration using synthetic data. "
    "Not a medical diagnosis."
)


@router.get("/disease/info")
def disease_prediction_info():
    try:
        bundle = get_model_bundle()

    except ModelNotReady:
        return {
            "available": False,
            "symptoms": [],
            "message": (
                "The trained model did not meet its validation criteria."
            ),
            "disclaimer": DISCLAIMER,
        }

    except ModelUnavailable:
        return {
            "available": False,
            "symptoms": [],
            "message": (
                "The locally trained prediction model is not available."
            ),
            "disclaimer": DISCLAIMER,
        }

    return {
        "available": True,
        "symptoms": list(bundle.active_feature_names),
        "message": (
            "Model passed the documented educational validation gate."
        ),
        "disclaimer": DISCLAIMER,
        "validation_criteria_met": True,
    }


@router.post(
    "/disease",
    response_model=DiseasePredictionResponse,
)
def predict_disease(
    payload: DiseasePredictionRequest,
    user=Depends(get_current_user),
):
    try:
        bundle = get_model_bundle()

    except (ModelNotReady, ModelUnavailable) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "The educational prediction model is not currently available."
            ),
        ) from exc

    try:
        return predict(bundle, payload.symptoms)

    except UnsupportedSymptoms as exc:
        raise HTTPException(
            status_code=422,
            detail=(
                "Select symptoms from the supported symptom list."
            ),
        ) from exc