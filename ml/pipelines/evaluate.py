"""Evaluation runner for the trained Shawn intent ensemble model."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, f1_score


def evaluate_registry_model(
    *,
    registry_dir: Path | None = None,
    min_accuracy: float = 0.70,
) -> dict[str, Any]:
    """Load the active evaluation report and run inference sanity checks on multilingual probes."""
    ml_root = Path(__file__).resolve().parents[1]
    reg_dir = registry_dir or (ml_root / "models" / "registry")
    active_meta = json.loads((reg_dir / "active_model.json").read_text(encoding="utf-8"))
    version_tag = active_meta["active_version"]
    report = json.loads((reg_dir / version_tag / "evaluation_report.json").read_text(encoding="utf-8"))
    bundle = joblib.load(active_meta["artifact_path"])

    probes = [
        ("Pay my child's school fees", "PAY_SCHOOL_FEES", "en"),
        ("How much do I owe the municipality?", "CHECK_BALANCE", "en"),
        ("Purchase electricity worth $20", "PAY_ELECTRICITY", "en"),
        ("Show my last five transactions", "VIEW_TRANSACTIONS", "en"),
        ("Remind me to pay my rates next month", "SCHEDULE_REMINDER", "en"),
        ("Bhadhara mari yechikoro yemwana wangu", "PAY_SCHOOL_FEES", "sn"),
        ("Tenga magetsi eZESA emadhora 20", "PAY_ELECTRICITY", "sn"),
        ("Bhadala imithelo yekhansili", "PAY_COUNCIL_RATES", "nd"),
        ("Ngikhombise zonke izikwelede zami", "VIEW_OUTSTANDING_BILLS", "nd"),
    ]

    classes = bundle["classes"]
    p1 = bundle["primary_model"].predict_proba([p[0] for p in probes])
    p2 = bundle["secondary_model"].predict_proba([p[0] for p in probes])
    probs = bundle["weights"]["primary"] * p1 + bundle["weights"]["secondary"] * p2
    preds = [str(classes[idx]) for idx in np.argmax(probs, axis=1)]

    probe_acc = float(accuracy_score([p[1] for p in probes], preds))
    probe_f1 = float(f1_score([p[1] for p in probes], preds, average="macro", zero_division=0))

    passed = report["accuracy"] >= min_accuracy and probe_acc >= 0.75
    return {
        "version_tag": version_tag,
        "held_out_accuracy": report["accuracy"],
        "held_out_macro_f1": report["macro_f1"],
        "per_language_accuracy": report["per_language_accuracy"],
        "probe_accuracy": round(probe_acc, 4),
        "probe_macro_f1": round(probe_f1, 4),
        "passed": passed,
        "probe_details": [
            {"text": text, "expected": exp, "predicted": pred, "lang": lang}
            for (text, exp, lang), pred in zip(probes, preds)
        ],
    }


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    res = evaluate_registry_model()
    print(json.dumps(res, indent=2))
    if not res["passed"]:
        raise SystemExit(1)
