"""Download the self-hosted Apache-2.0 Vosk English acoustic model for offline Shawn STT."""

from __future__ import annotations

import shutil
import urllib.request
import zipfile
from pathlib import Path

MODEL_NAME = "vosk-model-small-en-us-0.15"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"


def ensure_vosk_model() -> Path:
    shawn_root = Path(__file__).resolve().parents[2]
    target_root = shawn_root / "ml" / "models" / "vosk"
    model_dir = target_root / MODEL_NAME
    if model_dir.exists() and (model_dir / "conf" / "model.conf").exists():
        print(f"Vosk model already present at {model_dir}")
        return model_dir

    target_root.mkdir(parents=True, exist_ok=True)
    zip_path = target_root / f"{MODEL_NAME}.zip"
    print(f"Downloading {MODEL_URL} -> {zip_path} ...")
    urllib.request.urlretrieve(MODEL_URL, zip_path)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_root)
    zip_path.unlink(missing_ok=True)
    print(f"Extracted offline Vosk model to {model_dir}")
    return model_dir


if __name__ == "__main__":
    ensure_vosk_model()
