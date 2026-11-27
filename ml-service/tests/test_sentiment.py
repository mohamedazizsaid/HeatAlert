import numpy as np
from fastapi.testclient import TestClient

from app.main import create_app
from app.sentiment import detect_incoherence
from train_sentiment import train


class FakeSentimentModel:
    classes_ = np.array(["negatif", "neutre", "positif"])

    def predict_proba(self, texts):
        rows = []
        for text in texts:
            if "panne" in text:
                rows.append([0.9, 0.05, 0.05])
            elif "super" in text:
                rows.append([0.05, 0.05, 0.9])
            else:
                rows.append([0.2, 0.6, 0.2])
        return np.array(rows)


def make_client(tmp_path, model=FakeSentimentModel()):
    return TestClient(create_app(model_path=tmp_path / "missing.joblib", sentiment_model=model))


def test_sentiment_contract_and_incoherence(tmp_path):
    with make_client(tmp_path) as client:
        response = client.post("/predict/sentiment", json={"items": [
            {"id": 1, "commentaire": "Clim en panne", "note": 5},
            {"id": 2, "commentaire": "super endroit", "note": 5},
            {"id": 3, "commentaire": "ouvert à 9h", "note": None},
        ]})

    assert response.status_code == 200
    body = response.json()
    assert body["model_version"] == "test-injected-sentiment-model"
    first, second, third = body["results"]
    assert (first["id"], first["label"], first["incoherent"]) == (1, "negatif", True)
    assert "5/5" in first["incoherence_reason"]
    assert (second["label"], second["incoherent"]) == ("positif", False)
    assert third["label"] == "neutre"
    assert abs(sum(third["probabilities"].values()) - 1) < 1e-6


def test_sentiment_returns_503_without_model(tmp_path, monkeypatch):
    monkeypatch.setenv("HEATALERT_SENTIMENT_MODEL_PATH", str(tmp_path / "absent.joblib"))
    with TestClient(create_app(model_path=tmp_path / "missing.joblib")) as client:
        response = client.post("/predict/sentiment", json={"items": [{"commentaire": "test"}]})
        health = client.get("/health").json()
    assert response.status_code == 503
    assert health["sentiment_model_loaded"] is False


def test_sentiment_rejects_empty_payload(tmp_path):
    with make_client(tmp_path) as client:
        assert client.post("/predict/sentiment", json={"items": []}).status_code == 422
        assert client.post("/predict/sentiment", json={"items": [{"commentaire": ""}]}).status_code == 422


def test_detect_incoherence_rules():
    assert detect_incoherence(1, "positif", 0.9) is not None
    assert detect_incoherence(4, "negatif", 0.8) is not None
    assert detect_incoherence(4, "negatif", 0.4) is None  # trop peu sûr
    assert detect_incoherence(3, "negatif", 0.9) is None
    assert detect_incoherence(None, "positif", 0.9) is None


def test_trained_model_generalises_to_handwritten_reviews(tmp_path):
    report = train(tmp_path)
    assert report["status"] == "trained_and_evaluated"
    assert report["test_metrics"]["f1_macro"] >= 0.75
    assert (tmp_path / "sentiment_model.joblib").exists()
