"""Train the KrishiMitra AI Plant Disease CNN (MobileNetV2 transfer learning).

Uses Keras 3 (supports TensorFlow / PyTorch / JAX backends depending on install).

Expected folder layout:
    datasets/plant_disease/
        Tomato___Early_blight/
            img1.jpg
            ...
        Tomato___Healthy/
            ...

Usage:
    python ml/disease_detection/train.py --data datasets/plant_disease --epochs 12
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL_OUT = ROOT / "trained_models" / "plant_disease_model.keras"
LABELS_OUT = ROOT / "trained_models" / "plant_disease_labels.json"


def train(data_dir: Path, epochs: int = 12, batch_size: int = 32, img_size: int = 224) -> None:
    if not data_dir.exists():
        raise FileNotFoundError(
            f"Dataset folder not found: {data_dir}\n"
            "Place a PlantVillage-style class-subdirectory dataset at datasets/plant_disease/."
        )

    import keras
    from keras import layers

    train_ds = keras.utils.image_dataset_from_directory(
        data_dir,
        validation_split=0.2,
        subset="training",
        seed=42,
        image_size=(img_size, img_size),
        batch_size=batch_size,
    )
    val_ds = keras.utils.image_dataset_from_directory(
        data_dir,
        validation_split=0.2,
        subset="validation",
        seed=42,
        image_size=(img_size, img_size),
        batch_size=batch_size,
    )

    class_names = list(train_ds.class_names)
    num_classes = len(class_names)
    if num_classes < 2:
        raise ValueError("Need at least 2 class subdirectories to train a disease classifier.")

    aug = keras.Sequential(
        [
            layers.RandomFlip("horizontal"),
            layers.RandomRotation(0.1),
            layers.RandomZoom(0.1),
        ]
    )
    norm = layers.Rescaling(1.0 / 255.0)
    base = keras.applications.MobileNetV2(
        input_shape=(img_size, img_size, 3),
        include_top=False,
        weights="imagenet",
    )
    base.trainable = False

    inputs = keras.Input(shape=(img_size, img_size, 3))
    x = aug(inputs)
    x = norm(x)
    x = base(x, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.25)(x)
    outputs = layers.Dense(num_classes, activation="softmax")(x)

    model = keras.Model(inputs, outputs)
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=1e-3),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )

    history = model.fit(train_ds, validation_data=val_ds, epochs=epochs)

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    model.save(str(MODEL_OUT))
    LABELS_OUT.write_text(json.dumps(class_names, indent=2), encoding="utf-8")

    eval_out = ROOT / "ml" / "evaluation" / "disease_train_history.json"
    eval_out.parent.mkdir(parents=True, exist_ok=True)
    eval_out.write_text(
        json.dumps(
            {
                "classes": class_names,
                "epochs": epochs,
                "history": {k: [round(float(v), 4) for v in vals] for k, vals in history.history.items()},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[OK] Saved disease model to {MODEL_OUT}")
    print(f"[OK] Saved {num_classes} class labels to {LABELS_OUT}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=ROOT / "datasets" / "plant_disease")
    p.add_argument("--epochs", type=int, default=12)
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--img-size", type=int, default=224)
    args = p.parse_args()
    train(args.data, epochs=args.epochs, batch_size=args.batch_size, img_size=args.img_size)
