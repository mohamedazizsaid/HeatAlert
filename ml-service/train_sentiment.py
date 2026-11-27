"""Entraîne le modèle d'analyse de sentiment des avis sur les points de fraîcheur.

Modèle : TF-IDF (mots 1-2 grammes + caractères 2-5 grammes) → régression logistique.
Les n-grammes de caractères rendent le modèle robuste aux fautes de frappe, aux accents
manquants et aux mots en darija tunisienne écrits en lettres latines (« behi », « barcha »).

Usage :
    python train_sentiment.py --artifacts-dir artifacts/latest
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

from sentiment_data import HANDWRITTEN_TEST, LABELS, generate_training_corpus

MODEL_FILENAME = "sentiment_model.joblib"
REPORT_FILENAME = "sentiment_training_report.json"


def build_pipeline() -> Pipeline:
    features = FeatureUnion([
        (
            "words",
            TfidfVectorizer(
                lowercase=True,
                strip_accents="unicode",
                ngram_range=(1, 2),
                min_df=1,
                sublinear_tf=True,
            ),
        ),
        (
            "chars",
            TfidfVectorizer(
                lowercase=True,
                strip_accents="unicode",
                analyzer="char_wb",
                ngram_range=(2, 5),
                min_df=2,
                sublinear_tf=True,
            ),
        ),
    ])
    classifier = LogisticRegression(max_iter=3000, class_weight="balanced")
    return Pipeline([("features", features), ("clf", classifier)])


def train(artifacts_dir: Path, seed: int = 42) -> dict:
    train_rows = generate_training_corpus(seed=seed)
    x_train = [text for text, _ in train_rows]
    y_train = [label for _, label in train_rows]
    x_test = [text for text, _ in HANDWRITTEN_TEST]
    y_test = [label for _, label in HANDWRITTEN_TEST]

    search = GridSearchCV(
        build_pipeline(),
        param_grid={"clf__C": [0.5, 1.0, 3.0, 10.0]},
        scoring="f1_macro",
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=seed),
        n_jobs=1,
    )
    search.fit(x_train, y_train)
    model = search.best_estimator_

    y_pred = model.predict(x_test)
    report = {
        "status": "trained_and_evaluated",
        "task": "Analyse de sentiment des avis (positif / neutre / négatif)",
        "model_version": "sentiment-tfidf-logreg-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M"),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "algorithm": "TF-IDF (mots 1-2 + caractères 2-5) + LogisticRegression",
        "labels": LABELS,
        "best_params": search.best_params_,
        "cv_f1_macro_train": round(float(search.best_score_), 4),
        "train_size": len(x_train),
        "test_size": len(x_test),
        "test_set": "Avis complets écrits à la main, jamais vus à l'entraînement",
        "test_metrics": {
            "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "f1_macro": round(float(f1_score(y_test, y_pred, average="macro")), 4),
            "per_class": classification_report(y_test, y_pred, labels=LABELS, output_dict=True, zero_division=0),
            "confusion_matrix": {
                "labels": LABELS,
                "matrix": confusion_matrix(y_test, y_pred, labels=LABELS).tolist(),
            },
        },
        "errors_on_test": [
            {"text": text, "expected": expected, "predicted": predicted}
            for text, expected, predicted in zip(x_test, y_test, y_pred)
            if expected != predicted
        ],
    }

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, artifacts_dir / MODEL_FILENAME)
    (artifacts_dir / REPORT_FILENAME).write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=lambda o: o.tolist() if isinstance(o, np.ndarray) else str(o)),
        encoding="utf-8",
    )
    return report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows (cp1252)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts-dir", type=Path, default=Path("artifacts/latest"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    report = train(args.artifacts_dir, seed=args.seed)
    metrics = report["test_metrics"]
    print(f"Modèle : {report['model_version']}  (C={report['best_params']['clf__C']})")
    print(f"CV F1 macro (entraînement) : {report['cv_f1_macro_train']}")
    print(f"Test manuel — accuracy : {metrics['accuracy']}  |  F1 macro : {metrics['f1_macro']}")
    print(f"Erreurs sur le test : {len(report['errors_on_test'])}/{report['test_size']}")
    for err in report["errors_on_test"]:
        print(f"  - [{err['expected']} → {err['predicted']}] {err['text']}")
    print(f"Artefacts écrits dans {args.artifacts_dir}")


if __name__ == "__main__":
    main()
