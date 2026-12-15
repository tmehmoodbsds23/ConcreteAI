"""
Phase 0 verification for ConcreteAI.

- Loads existing .keras models (no training, no modification).
- Verifies architecture I/O contract and dummy inference.
- Verifies file integrity (size + SHA256) against recorded baseline.

Run from project root (with the project venv activated):
    python scripts/verify_models.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

# --- Configuration (from inspected metadata / model configs) ---
PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_FILES = {
    "custom_cnn": PROJECT_ROOT / "custom_cnn.keras",
    "mobilenetv2": PROJECT_ROOT / "mobilenetv2.keras",
}
EXPECTED = {
    "custom_cnn": {
        "size": 14597934,
        "sha256": "b01dd09956b7f2f2d27cf303a4bc5365a9a27beb0eb72d30482b1b673f9b90ff",
    },
    "mobilenetv2": {
        "size": 23840290,
        "sha256": "901d30ef6a94d63615466c99596c240f824a67f8085870cd03eacd961befb5ee",
    },
}
EXPECTED_INPUT_SHAPE = (None, 224, 224, 3)
EXPECTED_OUTPUT_SHAPE = (None, 1)
CLASS_NAMES = ["No Crack", "Crack"]  # index 0 = No Crack, index 1 = Crack
POSITIVE_CLASS = "Crack"  # sigmoid output is P(Crack)
THRESHOLD = 0.5


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def record_integrity() -> dict:
    record = {}
    for name, path in MODEL_FILES.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing model file: {path}")
        record[name] = {"size": path.stat().st_size, "sha256": sha256_file(path)}
    return record


def print_integrity(label: str, record: dict) -> None:
    print(f"\n== {label} ==")
    for name, info in record.items():
        print(f"{name}:")
        print(f"  path:   {MODEL_FILES[name]}")
        print(f"  size:   {info['size']}")
        print(f"  sha256: {info['sha256']}")


def verify_integrity(record: dict, expected: dict) -> list[str]:
    errors = []
    for name, exp in expected.items():
        got = record[name]
        if got["size"] != exp["size"]:
            errors.append(
                f"{name}: size changed (expected {exp['size']}, got {got['size']})"
            )
        if got["sha256"] != exp["sha256"]:
            errors.append(
                f"{name}: sha256 changed (expected {exp['sha256']}, got {got['sha256']})"
            )
    return errors


def load_model(path: Path):
    # Prefer standalone Keras 3 (matches save version 3.15.1). Fall back to tf.keras.
    load_errors = []
    try:
        import keras  # type: ignore

        print(f"  loader: standalone keras {keras.__version__}")
        return keras.models.load_model(path, compile=False)
    except Exception as e:  # noqa: BLE001
        load_errors.append(f"keras.models.load_model failed: {e!r}")

    try:
        import tensorflow as tf  # type: ignore

        print(f"  loader: tf.keras (tensorflow {tf.__version__})")
        return tf.keras.models.load_model(path, compile=False)
    except Exception as e:  # noqa: BLE001
        load_errors.append(f"tf.keras.models.load_model failed: {e!r}")

    raise RuntimeError("Could not load model. Errors:\n- " + "\n- ".join(load_errors))


def check_shape(actual, expected, label: str) -> list[str]:
    # actual may be a tuple like (None, 224, 224, 3)
    actual_t = tuple(actual)
    if actual_t != tuple(expected):
        return [f"{label}: expected {expected}, got {actual_t}"]
    return []


def main() -> int:
    print("=== ConcreteAI Phase 0 Model Verification ===")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Python: {sys.version}")

    # Import/runtime versions
    try:
        import tensorflow as tf  # type: ignore

        print(f"TensorFlow: {tf.__version__}")
        gpus = tf.config.list_physical_devices("GPU")
        print(f"GPU devices: {gpus if gpus else 'none (CPU mode)'}")
    except Exception as e:  # noqa: BLE001
        print(f"TensorFlow import failed: {e!r}")
        tf = None  # type: ignore

    try:
        import keras  # type: ignore

        print(f"Keras (standalone): {keras.__version__}")
    except Exception as e:  # noqa: BLE001
        print(f"Keras (standalone) import failed: {e!r}")

    print(f"NumPy: {np.__version__}")

    # Baseline integrity (before load)
    before = record_integrity()
    print_integrity("FILE INTEGRITY (BEFORE LOAD)", before)
    pre_errors = verify_integrity(before, EXPECTED)
    if pre_errors:
        print("\n[ERROR] Baseline integrity mismatch before loading:")
        for err in pre_errors:
            print(f" - {err}")
        return 2
    print("Baseline integrity: OK (matches recorded size + SHA256).")

    # Dummy input: RGB float32 pixels in [0, 255] (models contain internal Rescaling)
    rng = np.random.default_rng(42)
    dummy = rng.uniform(0.0, 255.0, size=(1, 224, 224, 3)).astype(np.float32)
    print("\n== DUMMY INPUT ==")
    print(f"shape={dummy.shape} dtype={dummy.dtype} min={dummy.min():.4f} max={dummy.max():.4f}")

    errors: list[str] = []
    results = {}

    for name, path in MODEL_FILES.items():
        print(f"\n{'=' * 60}")
        print(f"MODEL: {name} ({path.name})")
        print(f"{'=' * 60}")
        try:
            model = load_model(path)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: load failed: {e!r}")
            print(f"[ERROR] load failed: {e!r}")
            continue

        # Summary
        print("\n-- Model summary --")
        model.summary()

        # Shape checks
        input_shape = model.input_shape
        output_shape = model.output_shape
        print("\n-- Shape check --")
        print(f"input_shape:  {input_shape}")
        print(f"output_shape: {output_shape}")
        errors.extend(check_shape(input_shape, EXPECTED_INPUT_SHAPE, f"{name} input_shape"))
        errors.extend(check_shape(output_shape, EXPECTED_OUTPUT_SHAPE, f"{name} output_shape"))

        # Inference
        print("\n-- Dummy inference --")
        pred = model.predict(dummy, verbose=0)
        pred_arr = np.asarray(pred)
        print(f"raw prediction: {pred_arr}")
        print(f"prediction shape: {pred_arr.shape} dtype={pred_arr.dtype}")

        if pred_arr.shape != (1, 1):
            errors.append(f"{name}: prediction shape expected (1, 1), got {pred_arr.shape}")

        value = float(pred_arr.squeeze())
        finite = np.isfinite(value)
        in_range = 0.0 <= value <= 1.0
        label = CLASS_NAMES[1] if value >= THRESHOLD else CLASS_NAMES[0]
        confidence = value if value >= THRESHOLD else (1.0 - value)

        print(f"sigmoid P(Crack): {value:.8f}")
        print(f"finite: {finite}")
        print(f"in_[0,1]: {in_range}")
        print(f"threshold: {THRESHOLD}")
        print(f"predicted_label: {label}")
        print(f"confidence_for_label: {confidence:.8f}")

        if not finite:
            errors.append(f"{name}: prediction is not finite ({value})")
        if not in_range:
            errors.append(f"{name}: prediction out of [0,1] ({value})")

        # Basic sanity: value is not NaN and model produced a probability-like output
        results[name] = {
            "input_shape": str(input_shape),
            "output_shape": str(output_shape),
            "sigmoid_p_crack": value,
            "finite": bool(finite),
            "in_range_0_1": bool(in_range),
            "predicted_label": label,
        }

        # Free model reference (best effort)
        del model

    # Integrity after (must be unchanged)
    after = record_integrity()
    print_integrity("FILE INTEGRITY (AFTER LOAD/INFERENCE)", after)
    post_errors = verify_integrity(after, EXPECTED)
    if post_errors:
        print("\n[ERROR] Integrity mismatch AFTER loading/inference:")
        for err in post_errors:
            print(f" - {err}")
        errors.extend(post_errors)
    else:
        print("Post-run integrity: OK (files unchanged).")

    # Final report
    print("\n" + "=" * 60)
    print("VERIFICATION RESULT")
    print("=" * 60)
    print(json.dumps(results, indent=2))
    if errors:
        print(f"\nFAILED ({len(errors)} issue(s)):")
        for err in errors:
            print(f" - {err}")
        return 1

    print("\nPASSED: both models loaded, shapes valid, dummy inference finite and in [0,1], files unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
