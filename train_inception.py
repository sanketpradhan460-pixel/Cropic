#!/usr/bin/env python3
"""
Train / fine-tune the CropSathi InceptionV3 leaf disease classifier on a labeled dataset
using memory-efficient tf.data streaming from disk and Apple Metal / GPU acceleration.

Saves best checkpoint after every epoch (monitor='val_accuracy') so progress is preserved.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile

import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models
from tensorflow.keras.applications.inception_v3 import InceptionV3

IMAGE_SIZE = (224, 224)
VALID_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def resolve_dataset_dirs(dataset_dir: Path) -> tuple[Path, Path | None, Path | None]:
    """Detect Train, Val, and optional Test directories."""
    train_dir = val_dir = test_dir = None
    for name in ("train", "Train", "TRAIN"):
        if (dataset_dir / name).is_dir():
            train_dir = dataset_dir / name
            break
    for name in ("val", "valid", "validation", "Val", "Valid"):
        if (dataset_dir / name).is_dir():
            val_dir = dataset_dir / name
            break
    for name in ("test", "Test", "TEST"):
        if (dataset_dir / name).is_dir():
            test_dir = dataset_dir / name
            break
    if train_dir is not None:
        if val_dir is None and test_dir is not None:
            return train_dir, test_dir, None
        return train_dir, val_dir, test_dir
    return dataset_dir, None, None


def augment_batch(images, labels):
    """Metal-safe CPU augmentation executed in tf.data pipeline."""
    images = tf.image.random_flip_left_right(images)
    images = tf.image.random_flip_up_down(images)
    images = tf.image.random_brightness(images, max_delta=18.0)
    images = tf.image.random_contrast(images, lower=0.88, upper=1.12)
    images = tf.clip_by_value(images, 0.0, 255.0)
    return images, labels


def preprocess_batch(images, labels):
    """Scale [0, 255] pixels to [-1, 1] matching InceptionV3 preprocess_input."""
    return (tf.cast(images, tf.float32) / 127.5) - 1.0, labels


def build_streaming_datasets(dataset_dir: Path, batch_size: int, val_split: float = 0.2, seed: int = 42):
    train_root, val_root, test_root = resolve_dataset_dirs(dataset_dir)
    autotune = tf.data.AUTOTUNE

    if val_root is not None:
        raw_train_ds = tf.keras.utils.image_dataset_from_directory(
            train_root,
            image_size=IMAGE_SIZE,
            batch_size=batch_size,
            label_mode="int",
            shuffle=True,
            seed=seed,
        )
        raw_val_ds = tf.keras.utils.image_dataset_from_directory(
            val_root,
            image_size=IMAGE_SIZE,
            batch_size=batch_size,
            label_mode="int",
            shuffle=False,
        )
    else:
        raw_train_ds = tf.keras.utils.image_dataset_from_directory(
            train_root,
            validation_split=val_split,
            subset="training",
            seed=seed,
            image_size=IMAGE_SIZE,
            batch_size=batch_size,
            label_mode="int",
            shuffle=True,
        )
        raw_val_ds = tf.keras.utils.image_dataset_from_directory(
            train_root,
            validation_split=val_split,
            subset="validation",
            seed=seed,
            image_size=IMAGE_SIZE,
            batch_size=batch_size,
            label_mode="int",
            shuffle=False,
        )

    class_names = list(raw_train_ds.class_names)
    train_ds = (
        raw_train_ds
        .map(augment_batch, num_parallel_calls=autotune)
        .map(preprocess_batch, num_parallel_calls=autotune)
        .prefetch(autotune)
    )
    val_ds = raw_val_ds.map(preprocess_batch, num_parallel_calls=autotune).prefetch(autotune)

    test_ds = None
    if test_root is not None:
        raw_test_ds = tf.keras.utils.image_dataset_from_directory(
            test_root,
            image_size=IMAGE_SIZE,
            batch_size=batch_size,
            label_mode="int",
            shuffle=False,
        )
        test_ds = raw_test_ds.map(preprocess_batch, num_parallel_calls=autotune).prefetch(autotune)

    return class_names, train_ds, val_ds, test_ds, train_root, val_root


def load_backbone(existing_model_path: Path):
    """Load InceptionV3 convolutional backbone (ImageNet or existing local model)."""
    try:
        base = InceptionV3(
            weights="imagenet",
            include_top=False,
            input_shape=(IMAGE_SIZE[0], IMAGE_SIZE[1], 3),
        )
        return base, "imagenet"
    except Exception:
        if existing_model_path.exists():
            prev = tf.keras.models.load_model(str(existing_model_path), compile=False)
            mixed10 = prev.get_layer("mixed10").output
            base = tf.keras.Model(inputs=prev.input, outputs=mixed10, name="inception_v3_local_backbone")
            return base, "local_model_inception"
        base = InceptionV3(
            weights=None,
            include_top=False,
            input_shape=(IMAGE_SIZE[0], IMAGE_SIZE[1], 3),
        )
        return base, "random_init"


def compute_class_weights_from_dir(train_root: Path, class_names: list[str]) -> dict[int, float]:
    counts = []
    for cname in class_names:
        cdir = train_root / cname
        cnt = sum(1 for p in cdir.rglob("*") if p.is_file() and p.suffix.lower() in VALID_EXTS)
        counts.append(max(1, cnt))
    total = float(sum(counts))
    n = len(class_names)
    return {i: float(total / (n * counts[i])) for i in range(n)}


def evaluate_streaming(model, ds, class_names: list[str], prefix: str = "val") -> tuple[dict, int]:
    y_true_parts = []
    prob_parts = []
    for batch_x, batch_y in ds:
        y_true_parts.append(batch_y.numpy())
        prob_parts.append(model(batch_x, training=False).numpy())

    y_true = np.concatenate(y_true_parts, axis=0)
    probs = np.concatenate(prob_parts, axis=0)
    preds = np.argmax(probs, axis=1)

    eps = 1e-7
    clipped = np.clip(probs, eps, 1.0 - eps)
    nll = float(-np.mean(np.log(clipped[np.arange(len(y_true)), y_true])))

    accuracy = float(np.mean(preds == y_true))
    top3_acc = None
    if len(class_names) >= 3:
        top3 = np.argsort(probs, axis=1)[:, -3:]
        top3_acc = float(np.mean([y_true[i] in top3[i] for i in range(len(y_true))]))

    per_class = {}
    for idx, cname in enumerate(class_names):
        tp = int(np.sum((preds == idx) & (y_true == idx)))
        fp = int(np.sum((preds == idx) & (y_true != idx)))
        fn = int(np.sum((preds != idx) & (y_true == idx)))
        support = int(np.sum(y_true == idx))
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_class[cname] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "support": support,
        }

    return {
        f"{prefix}_accuracy": round(accuracy, 4),
        f"{prefix}_top3_accuracy": round(top3_acc, 4) if top3_acc is not None else None,
        f"{prefix}_loss": round(nll, 4),
        "per_class": per_class,
    }, int(len(y_true))


def train(args):
    dataset_dir = Path(args.dataset).resolve()
    if not dataset_dir.is_dir():
        raise SystemExit(f"Dataset directory not found: {dataset_dir}")

    print(f"Streaming dataset from: {dataset_dir}")
    print(f"Devices: {tf.config.list_physical_devices()}")
    class_names, train_ds, val_ds, test_ds, train_root, val_root = build_streaming_datasets(
        dataset_dir, batch_size=args.batch_size, val_split=args.val_split
    )
    num_classes = len(class_names)
    print(f"Discovered {num_classes} classes.")

    output_model = Path(args.output_model).resolve()
    labels_path = Path(args.output_labels).resolve()
    metrics_path = Path(args.output_metrics).resolve()
    backup_path = output_model.with_suffix(".backup.h5")

    # Resolve backbone BEFORE modifying any existing production artifact
    base, backbone_source = load_backbone(backup_path if backup_path.exists() else output_model)
    print(f"Loaded InceptionV3 backbone ({backbone_source})")

    labels_payload = {str(i): cname for i, cname in enumerate(class_names)}

    base.trainable = False
    inputs = layers.Input(shape=(IMAGE_SIZE[0], IMAGE_SIZE[1], 3))
    x = base(inputs, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.3)(x)
    outputs = layers.Dense(num_classes, activation="softmax")(x)
    model = models.Model(inputs, outputs)

    optimizer_cls = getattr(tf.keras.optimizers, "legacy", tf.keras.optimizers).Adam
    model.compile(
        optimizer=optimizer_cls(learning_rate=args.lr),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )

    class_weights = compute_class_weights_from_dir(train_root, class_names)
    output_model.parent.mkdir(parents=True, exist_ok=True)
    labels_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="cropsathi_stage_", dir=str(output_model.parent)) as tmp_dir:
        stage_dir = Path(tmp_dir)
        staged_model = stage_dir / output_model.name
        staged_labels = stage_dir / labels_path.name
        staged_metrics = stage_dir / metrics_path.name

        ckpt = tf.keras.callbacks.ModelCheckpoint(
            filepath=str(staged_model),
            monitor="val_accuracy",
            save_best_only=True,
            mode="max",
            verbose=1,
        )
        callbacks = [
            ckpt,
            tf.keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=3, restore_best_weights=True),
            tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2, min_lr=1e-6),
        ]

        print(f"--- Stage 1: Training classification head ({args.epochs} epochs max) ---")
        model.fit(
            train_ds,
            validation_data=val_ds,
            epochs=args.epochs,
            class_weight=class_weights,
            callbacks=callbacks,
            verbose=1,
        )

        if args.finetune_epochs > 0:
            print(f"--- Stage 2: Fine-tuning upper Inception blocks ({args.finetune_epochs} epochs max) ---")
            base.trainable = True
            for layer in base.layers[:-60]:
                layer.trainable = False
            model.compile(
                optimizer=optimizer_cls(learning_rate=args.finetune_lr),
                loss="sparse_categorical_crossentropy",
                metrics=["accuracy"],
            )
            model.fit(
                train_ds,
                validation_data=val_ds,
                epochs=args.finetune_epochs,
                class_weight=class_weights,
                callbacks=callbacks,
                verbose=1,
            )

        if not staged_model.is_file():
            raise RuntimeError("Training completed without producing a staged checkpoint; existing artifacts kept intact.")

        best_model = tf.keras.models.load_model(str(staged_model), compile=False)
        staged_output_count = int(best_model.output_shape[-1])
        if staged_output_count != num_classes:
            raise RuntimeError(
                f"Staged model outputs ({staged_output_count}) do not match dataset class count ({num_classes})."
            )

        smoke = best_model.predict(np.zeros((1, IMAGE_SIZE[0], IMAGE_SIZE[1], 3), dtype=np.float32), verbose=0)
        if smoke.shape != (1, num_classes) or not np.all(np.isfinite(smoke)):
            raise RuntimeError(f"Smoke prediction validation failed with shape {smoke.shape}.")

        eval_stats, val_samples = evaluate_streaming(best_model, val_ds, class_names, prefix="val")

        test_metrics = {}
        if test_ds is not None:
            test_eval, test_samples = evaluate_streaming(best_model, test_ds, class_names, prefix="test")
            test_metrics = {
                "test_samples": test_samples,
                "test_loss": test_eval["test_loss"],
                "test_accuracy": test_eval["test_accuracy"],
                "test_top3_accuracy": test_eval["test_top3_accuracy"],
            }

        train_samples = int(sum(1 for p in train_root.rglob("*") if p.is_file() and p.suffix.lower() in VALID_EXTS))
        if val_root is None:
            train_samples = max(0, train_samples - val_samples)

        metrics_payload = {
            "model_version": f"InceptionV3-CropSathi-{num_classes}c",
            "backbone_source": backbone_source,
            "num_classes": num_classes,
            "classes": class_names,
            "train_samples": train_samples,
            "val_samples": val_samples,
            **eval_stats,
            **test_metrics,
            "trained_at": datetime.now(timezone.utc).isoformat(),
        }

        staged_labels.write_text(json.dumps(labels_payload, indent=2), encoding="utf-8")
        staged_metrics.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

        if output_model.exists():
            shutil.copy2(output_model, backup_path)
            print(f"Backed up previous model to: {backup_path}")

        os.replace(staged_model, output_model)
        os.replace(staged_labels, labels_path)
        os.replace(staged_metrics, metrics_path)

    print(f"\nSaved model:   {output_model}")
    print(f"Saved labels:  {labels_path}")
    print(f"Saved metrics: {metrics_path}")
    print(f"Measured validation accuracy: {eval_stats['val_accuracy']*100:.2f}% (val_loss={eval_stats['val_loss']:.4f})")
    if test_metrics:
        print(f"Measured test accuracy:       {test_metrics['test_accuracy']*100:.2f}% (test_loss={test_metrics['test_loss']:.4f})")


def main():
    parser = argparse.ArgumentParser(description="Fine-tune CropSathi InceptionV3 leaf classifier.")
    parser.add_argument("--dataset", required=True, help="Path to labeled dataset directory.")
    parser.add_argument("--epochs", type=int, default=3, help="Head training epochs (default: 3).")
    parser.add_argument("--finetune-epochs", type=int, default=3, help="Fine-tuning epochs (default: 3).")
    parser.add_argument("--batch-size", type=int, default=64, help="Batch size (default: 64).")
    parser.add_argument("--lr", type=float, default=1e-3, help="Head learning rate.")
    parser.add_argument("--finetune-lr", type=float, default=1e-5, help="Fine-tune learning rate.")
    parser.add_argument("--val-split", type=float, default=0.2, help="Validation split ratio (default: 0.2).")
    parser.add_argument("--output-model", default="model_inception.h5")
    parser.add_argument("--output-labels", default="model_labels.json")
    parser.add_argument("--output-metrics", default="model_metrics.json")
    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()
