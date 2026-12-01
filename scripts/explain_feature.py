"""Print a local model score and TreeSHAP explanation for one C-06 feature JSON file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import joblib

from aml.scoring.models import score_one_feature_message


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feature_json", type=Path, help="One C-06 feature message")
    parser.add_argument("--bundle", type=Path,
                        default=ROOT / "artifacts/models-light-demo/aml_seed_44.joblib")
    parser.add_argument("--model", choices=("rules", "isolation_forest", "xgboost"), default="xgboost")
    args = parser.parse_args()
    if not args.bundle.exists():
        parser.error(f"Modèle absent : {args.bundle}; entraînez avec `manage.py train-scoring`.")
    payload = json.loads(args.feature_json.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), dict):
        parser.error("Le JSON doit contenir un objet `features`.")
    bundle = joblib.load(args.bundle)
    score, fired_rules, top_features = score_one_feature_message(
        payload["features"], bundle, args.model
    )
    result = {
        "account_id": payload.get("account_id"),
        "tx_id": payload.get("tx_id"),
        "model": args.model,
        "risk_score": score,
        "alert_threshold": bundle["thresholds"][args.model],
        "fired_rules": fired_rules,
        "top_local_contributions": top_features,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
