"""Evaluate a trained Plant Disease Keras model on a validation directory."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def evaluate(data_dir: Path, model_path: Path, img_size: int = 224) -> None:
    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")
    if not data_dir.exists():
        raise FileNotFoundError(f"Evaluation folder not found: {data_dir}")

    import keras

    model = keras.models.load_model(str(model_path))
    ds = keras.utils.image_dataset_from_directory(data_dir, image_size=(img_size, img_size), shuffle=False)
    loss, acc = model.evaluate(ds, verbose=1)
    out = ROOT / "ml" / "evaluation" / "disease_eval_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"loss": round(float(loss), 4), "accuracy": round(float(acc), 4)}, indent=2), encoding="utf-8")
    print(f"[OK] Loss: {loss:.4f} | Accuracy: {acc:.4f}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=ROOT / "datasets" / "plant_disease")
    p.add_argument("--model", type=Path, default=ROOT / "trained_models" / "plant_disease_model.keras")
    args = p.parse_args()
    evaluate(args.data, args.model)
