"""Run focused, single-seed phase-6 ablation or adversarial checks locally."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aml.scoring.dataset import FEATURE_NAMES, build_account_days, temporal_masks
from aml.scoring.models import (
    _classification_metrics,
    _fit_bundle,
    _require_ml,
    _score_bundle,
    load_config,
)

VELOCITY_FEATURES = {
    "tx_count_1h", "total_amount_1h_mad", "distinct_counterparties_1h",
    "tx_count_24h", "total_amount_24h_mad", "distinct_counterparties_24h",
    "tx_count_7d", "total_amount_7d_mad", "distinct_counterparties_7d",
    "avg_in_to_out_delay_s_24h",
}


def _light_config(seed: int, config_path: str) -> dict[str, Any]:
    config = load_config(config_path)
    config["dataset_profile"] = "light"
    config["seeds"] = [seed]
    config["artifact_dir"] = str(ROOT / "artifacts" / "models-light-demo")
    config["report_json"] = str(ROOT / "reports" / f"phase56-light-seed{seed}.json")
    config["report_markdown"] = str(ROOT / "reports" / f"phase56-light-seed{seed}.md")
    return config


def run_ablation(seed: int, config_path: str) -> Path:
    """Train/evaluate complete, no-graph and no-velocity variants on one light seed."""
    base = _light_config(seed, config_path)
    transactions = Path(base["transactions_pattern"].format(profile="light", seed=seed))
    labels = Path(base["labels_pattern"].format(profile="light", seed=seed))
    rows = build_account_days(transactions, labels, **base["features"])
    splits = temporal_masks(rows, base["evaluation"])
    test_rows = [rows[index] for index in splits["test"]]
    variants = {
        "complet": list(FEATURE_NAMES),
        "sans_graphe": [name for name in FEATURE_NAMES if not name.startswith("graph_")],
        "sans_vitesse": [name for name in FEATURE_NAMES if name not in VELOCITY_FEATURES],
    }
    summaries: dict[str, Any] = {}
    baseline_bundle_path = Path(base["artifact_dir"]) / f"aml_seed_{seed}.joblib"
    if not baseline_bundle_path.exists():
        raise FileNotFoundError(
            f"Baseline léger manquant: {baseline_bundle_path}; "
            "entraîner la configuration light de démonstration d'abord."
        )
    baseline_bundle = _require_ml()[0].load(baseline_bundle_path)
    for variant, feature_names in variants.items():
        config = copy.deepcopy(base)
        config["model_feature_names"] = feature_names
        config["artifact_dir"] = str(Path(base["artifact_dir"]) / variant)
        config["report_json"] = str(ROOT / "reports" / f"phase56-light-seed{seed}-{variant}.json")
        config["report_markdown"] = str(
            ROOT / "reports" / f"phase56-light-seed{seed}-{variant}.md"
        )
        if variant == "complet" and tuple(baseline_bundle["feature_names"]) == tuple(feature_names):
            bundle = baseline_bundle
        else:
            bundle_path = Path(config["artifact_dir"]) / f"{variant}-seed-{seed}.joblib"
            bundle = _fit_bundle(
                rows, splits["train"], splits["validation"], config, seed,
                artifact_path=bundle_path,
            )
        scores = _score_bundle(test_rows, bundle)
        summaries[variant] = {
            model: _classification_metrics(
                test_rows, values, float(bundle["thresholds"][model]), config["evaluation"]
            )
            for model, values in scores.items()
        }
        variant_json = {
            "seed": seed,
            "profile": "light",
            "feature_names": list(feature_names),
            "thresholds_calibrated_on_validation": bundle["thresholds"],
            "test_metrics": summaries[variant],
        }
        Path(config["report_json"]).write_text(
            json.dumps(variant_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    output = ROOT / "reports" / f"phase56-light-seed{seed}-ablation.json"
    output.write_text(json.dumps(summaries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        f"# Ablation légère — graine {seed}", "",
        (
            "Données synthétiques `light`; résultat exploratoire à une seule graine. "
            "Chaque variante est réentraînée et son seuil est calibré sur validation."
        ), "",
        "| Variante | PR-AUC moyenne | Précision@k | Rappel@k | Cas détectés / total |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, result in summaries.items():
        xgb = result["xgboost"]
        pr = xgb["pr_auc_average_precision"]
        precision = xgb["precision_at_k"]
        recall = xgb["recall_at_k"]
        lines.append(
            f"| {name} | {pr!s} | {precision!s} | {recall!s} | "
            f"{xgb['top_k_cases']['detected']}/{xgb['top_k_cases']['total']} |"
        )
    output.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output


def _adversarial_features(row: dict[str, Any]) -> dict[str, Any]:
    changed = copy.deepcopy(row)
    features = changed["features"]
    for name in ("total_amount_1h_mad", "total_amount_24h_mad", "total_amount_7d_mad",
                 "amount_to_avg_ratio"):
        if features.get(name) is not None:
            features[name] = float(features[name]) * 0.60
    for name in ("near_threshold_share_24h", "near_threshold_share_7d"):
        if features.get(name) is not None:
            features[name] = float(features[name]) * 0.50
    delay = features.get("avg_in_to_out_delay_s_24h")
    if delay is not None:
        features["avg_in_to_out_delay_s_24h"] = float(delay) * 2.5
    return changed


def run_drift(seed: int, config_path: str) -> Path:
    """Compare frozen scoring under test-only evasion and training-only adaptation."""
    joblib, _, _, _ = _require_ml()
    config = _light_config(seed, config_path)
    bundle_path = Path(config["artifact_dir"]) / f"aml_seed_{seed}.joblib"
    transactions = Path(config["transactions_pattern"].format(profile="light", seed=seed))
    labels = Path(config["labels_pattern"].format(profile="light", seed=seed))
    rows = build_account_days(transactions, labels, **config["features"])
    split = temporal_masks(rows, config["evaluation"])
    if not bundle_path.exists():
        raise FileNotFoundError(
            f"Artefact léger absent: {bundle_path}; "
            "exécuter d'abord `AML_SCORING_CONFIG=config/scoring_demo.yaml python manage.py train-scoring`."
        )
    bundle = joblib.load(bundle_path)
    test_rows = [rows[index] for index in split["test"]]
    shifted_test = [
        _adversarial_features(row) if row["label"] else row for row in test_rows
    ]
    thresholds = float(bundle["thresholds"]["xgboost"])
    baseline = _classification_metrics(
        test_rows, _score_bundle(test_rows, bundle)["xgboost"], thresholds,
        config["evaluation"],
    )
    drifted = _classification_metrics(
        shifted_test, _score_bundle(shifted_test, bundle)["xgboost"], thresholds,
        config["evaluation"],
    )

    # Adapt using perturbed positive training examples only; test rows never enter fit/calibration.
    augmented_rows = list(rows)
    augmented_train = list(split["train"])
    for index in split["train"]:
        if rows[index]["label"]:
            augmented_rows.append(_adversarial_features(rows[index]))
            augmented_train.append(len(augmented_rows) - 1)
    recovery_bundle = _fit_bundle(
        augmented_rows, augmented_train, split["validation"], config, seed + 1000,
        artifact_path=Path(config["artifact_dir"]) / f"aml_seed_{seed}_retrained.joblib",
    )
    recovered = _classification_metrics(
        shifted_test,
        _score_bundle(shifted_test, recovery_bundle)["xgboost"],
        float(recovery_bundle["thresholds"]["xgboost"]),
        config["evaluation"],
    )
    output = ROOT / "reports" / f"phase56-light-seed{seed}-drift.json"
    result = {
        "seed": seed,
        "profile": "light",
        "perturbation": {
            "test_positive_rows_only": True,
            "amount_scale": 0.60,
            "near_threshold_share_scale": 0.50,
            "in_to_out_delay_scale": 2.5,
            "retraining": "append perturbed positive training rows; calibrate on unchanged validation",
        },
        "baseline_test": baseline,
        "adversarial_test_frozen_model": drifted,
        "adversarial_test_after_retraining": recovered,
        "test_cases": sorted({case for row in test_rows for case in row["active_cases"]}),
        "caveat": "One light seed and few test cases: exploratory, not a robust performance claim.",
    }
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    output.with_suffix(".md").write_text(
        "# Dérive adversariale légère\n\n"
        "Les changements sont appliqués aux lignes positives du test uniquement; le modèle de "+
        "récupération n'utilise que des positifs d'entraînement perturbés et la validation inchangée.\n\n"
        "| Mesure | Test normal | Test adversarial, modèle gelé | Test adversarial, réentraîné |\n"
        "|---|---:|---:|---:|\n"
        f"| PR-AUC | {baseline['pr_auc_average_precision']} | {drifted['pr_auc_average_precision']} | {recovered['pr_auc_average_precision']} |\n"
        f"| Rappel@k | {baseline['recall_at_k']} | {drifted['recall_at_k']} | {recovered['recall_at_k']} |\n"
        f"| Cas détectés | {baseline['top_k_cases']['detected']}/{baseline['top_k_cases']['total']} | "
        f"{drifted['top_k_cases']['detected']}/{drifted['top_k_cases']['total']} | "
        f"{recovered['top_k_cases']['detected']}/{recovered['top_k_cases']['total']} |\n\n"
        "Résultat exploratoire sur une graine légère; voir le JSON pour les paramètres complets.\n",
        encoding="utf-8",
    )
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("ablation", "drift"))
    parser.add_argument("--seed", type=int, default=44)
    parser.add_argument("--config", default="config/scoring_demo.yaml")
    args = parser.parse_args()
    output = (
        run_ablation(args.seed, args.config)
        if args.task == "ablation"
        else run_drift(args.seed, args.config)
    )
    print(f"Rapport écrit : {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
