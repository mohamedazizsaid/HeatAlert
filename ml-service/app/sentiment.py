"""Analyse de sentiment des avis citoyens sur les points de fraîcheur."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import joblib
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

SENTIMENT_MODEL_ENV = "HEATALERT_SENTIMENT_MODEL_PATH"
SENTIMENT_LABELS = {"negatif", "neutre", "positif"}

# Seuil de confiance au-delà duquel un désaccord note / texte est signalé.
INCOHERENCE_MIN_CONFIDENCE = 0.55


class SentimentItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int | None = Field(default=None, ge=1)
    commentaire: str = Field(min_length=1, max_length=2000)
    note: int | None = Field(default=None, ge=1, le=5)


class SentimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[SentimentItem] = Field(min_length=1, max_length=200)


class SentimentResult(BaseModel):
    id: int | None
    label: str
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[str, float]
    incoherent: bool
    incoherence_reason: str | None


class SentimentResponse(BaseModel):
    model_version: str
    results: list[SentimentResult]


def default_sentiment_model_path() -> Path:
    return Path(os.getenv(SENTIMENT_MODEL_ENV, "artifacts/latest/sentiment_model.joblib"))


def load_sentiment_model_bundle(model_path: Path) -> tuple[Any | None, dict[str, Any], str | None]:
    if not model_path.exists():
        return None, {}, f"Modèle de sentiment absent: {model_path} (lancer python train_sentiment.py)"
    try:
        model = joblib.load(model_path)
        if not hasattr(model, "predict_proba"):
            return None, {}, "Modèle de sentiment incompatible: predict_proba est absent."
        if set(getattr(model, "classes_", [])) != SENTIMENT_LABELS:
            return None, {}, "Classes du modèle de sentiment incompatibles avec l'API."
        report_path = model_path.with_name("sentiment_training_report.json")
        metadata = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        if metadata.get("status") != "trained_and_evaluated":
            return None, metadata, "Le rapport ne confirme pas un entraînement évalué."
        return model, metadata, None
    except Exception as error:  # pragma: no cover - dépend du fichier sur disque
        return None, {}, f"Modèle de sentiment illisible: {error}"


def detect_incoherence(note: int | None, label: str, confidence: float) -> str | None:
    """Signale un avis dont la note contredit nettement le texte."""
    if note is None or confidence < INCOHERENCE_MIN_CONFIDENCE:
        return None
    if note >= 4 and label == "negatif":
        return f"Note élevée ({note}/5) mais commentaire négatif"
    if note <= 2 and label == "positif":
        return f"Note basse ({note}/5) mais commentaire positif"
    return None


def create_sentiment_router() -> APIRouter:
    router = APIRouter()

    @router.post("/predict/sentiment", response_model=SentimentResponse)
    def predict_sentiment(payload: SentimentRequest, request: Request) -> SentimentResponse:
        model = getattr(request.app.state, "sentiment_model", None)
        if model is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=getattr(request.app.state, "sentiment_model_error", None) or "Modèle de sentiment non chargé.",
            )

        texts = [item.commentaire.strip() for item in payload.items]
        probas = model.predict_proba(texts)
        classes = [str(c) for c in model.classes_]

        results: list[SentimentResult] = []
        for item, row in zip(payload.items, probas):
            probabilities = {cls: round(float(p), 4) for cls, p in zip(classes, row)}
            label = max(probabilities, key=probabilities.get)
            confidence = probabilities[label]
            reason = detect_incoherence(item.note, label, confidence)
            results.append(SentimentResult(
                id=item.id,
                label=label,
                confidence=confidence,
                probabilities=probabilities,
                incoherent=reason is not None,
                incoherence_reason=reason,
            ))

        metadata = getattr(request.app.state, "sentiment_metadata", {}) or {}
        return SentimentResponse(
            model_version=str(metadata.get("model_version") or "sentiment-prototype"),
            results=results,
        )

    return router
