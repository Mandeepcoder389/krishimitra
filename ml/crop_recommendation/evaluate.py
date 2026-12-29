"""Evaluate the trained Crop Recommendation model against a held-out CSV dataset."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

FEATURE_COLS = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
ROOT = Path(__file__).resolve().parents[2]


def evaluate(data_path: Path, model_path: Path) -> None:
    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}. Train first using train.py.")
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found: {data_path}.")

    model = joblib.load(model_path)
    df = pd.read_csv(data_path).dropna(subset=FEATURE_COLS + ["label"])
    X = df[FEATURE_COLS].astype(float).values
    y = df["label"].astype(str).str.strip().values
    preds = model.predict(X)

    print(f"Accuracy: {accuracy_score(y, preds):.4f}")
    print(classification_report(y, preds))
    out = ROOT / "ml" / "evaluation" / "crop_eval_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "accuracy": round(float(accuracy_score(y, preds)), 4),
                "classes": [str(c) for c in model.classes_],
                "confusion_matrix": confusion_matrix(y, preds).tolist(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[OK] Wrote evaluation summary to {out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=ROOT / "datasets" / "Crop_recommendation.csv")
    p.add_argument("--model", type=Path, default=ROOT / "trained_models" / "crop_recommender.joblib")
    args = p.parse_args()
    evaluate(args.data, args.model)
