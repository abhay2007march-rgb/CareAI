from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DiseasePredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symptoms: list[str] = Field(min_length=1, max_length=30)

    @field_validator("symptoms")
    @classmethod
    def clean_symptoms(cls, symptoms: list[str]) -> list[str]:
        cleaned = [symptom.strip() for symptom in symptoms]
        if any(not symptom for symptom in cleaned):
            raise ValueError("Symptoms must be non-empty names from the supported list.")
        return list(dict.fromkeys(cleaned))


class DiseaseMatch(BaseModel):
    rank: int
    disease: str


class DiseasePredictionResponse(BaseModel):
    status: Literal["matched", "abstained"]
    possible_matches: list[DiseaseMatch] = Field(default_factory=list)
    message: str
    educational_only: Literal[True] = True
    disclaimer: str = "Educational demonstration using synthetic data. Not a medical diagnosis."
