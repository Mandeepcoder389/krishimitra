"""Train the KrishiMitra AI Crop Recommendation RandomForest model.

Usage:
    python ml/crop_recommendation/train.py --data datasets/Crop_recommendation.csv

Expected CSV columns:
    N, P, K, temperature, humidity, ph, rainfall, label
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import cross_val_score, train_test_split

FEATURE_COLS = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
ROOT = Path(__file__).resolve().parents[2]
MODEL_OUT = ROOT / "trained_models" / "crop_recommender.joblib"
META_OUT = ROOT / "trained_models" / "crop_recommender_meta.json"


def train(data_path: Path, model_out: Path = MODEL_OUT, meta_out: Path = META_OUT) -> dict:
    if not data_path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {data_path}.\n"
            "Download the Crop Recommendation CSV (columns: N,P,K,temperature,humidity,ph,rainfall,label) "
            "and place it at datasets/Crop_recommendation.csv before running this script."
        )

    df = pd.read_csv(data_path)
    missing = [c for c in FEATURE_COLS + ["label"] if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")

    df = df.dropna(subset=FEATURE_COLS + ["label"])
    X = df[FEATURE_COLS].astype(float).values
    y = df["label"].astype(str).str.strip().values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=18,
        min_samples_split=2,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    acc = float(accuracy_score(y_test, y_pred))
    macro_f1 = float(f1_score(y_test, y_pred, average="macro"))
    cv_scores = cross_val_score(model, X, y, cv=5, scoring="accuracy")

    model_out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_out)

    meta = {
        "model_name": "RandomForestClassifier (200 trees)",
        "features": FEATURE_COLS,
        "classes": sorted(list(set(y.tolist()))),
        "samples": int(len(df)),
        "metrics": {
            "test_accuracy": round(acc, 4),
            "macro_f1": round(macro_f1, 4),
            "cv5_mean_accuracy": round(float(cv_scores.mean()), 4),
            "cv5_std": round(float(cv_scores.std()), 4),
        },
        "report": classification_report(y_test, y_pred, output_dict=True),
    }
    meta_out.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"[OK] Saved model to {model_out}")
    print(f"[OK] Test accuracy: {acc:.4f} | Macro F1: {macro_f1:.4f} | 5-Fold CV: {cv_scores.mean():.4f}")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train KrishiMitra AI crop recommendation model")
    parser.add_argument("--data", type=Path, default=ROOT / "datasets" / "Crop_recommendation.csv")
    args = parser.parse_args()
    train(args.data)
