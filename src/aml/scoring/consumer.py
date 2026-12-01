"""Kafka inference worker for phase-4 base models (no label/database access)."""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Any

from aml.common.schemas import validate_alert, validate_score
from aml.scoring.models import load_config, score_one_feature_message

LOG = logging.getLogger("aml.scoring.consumer")


def _postgres_dsn() -> str:
    return (
        f"host={os.environ.get('POSTGRES_HOST', 'postgres')} "
        f"port={os.environ.get('POSTGRES_PORT', '5432')} "
        f"dbname={os.environ.get('POSTGRES_DB', 'aml')} "
        f"user={os.environ.get('POSTGRES_USER', 'aml')} "
        f"password={os.environ.get('POSTGRES_PASSWORD', 'aml_local_dev')}"
    )


def _persist_result(score: dict[str, Any], alert: dict[str, Any] | None) -> None:
    """Idempotently persist the Kafka output so Grafana can query live results."""
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError("Installez psycopg[binary] pour persister les résultats du scorer.") from exc
    scored_at = datetime.fromisoformat(score["ts"])
    with psycopg.connect(_postgres_dsn()) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS scores (
                 tx_id TEXT NOT NULL, account_id TEXT NOT NULL,
                 risk_score NUMERIC NOT NULL CHECK (risk_score BETWEEN 0 AND 1),
                 model_versions JSONB NOT NULL, scored_at TIMESTAMPTZ NOT NULL,
                 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                 PRIMARY KEY (account_id, tx_id))"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS alerts (
                 tx_id TEXT NOT NULL, account_id TEXT NOT NULL,
                 risk_score NUMERIC NOT NULL CHECK (risk_score BETWEEN 0 AND 1),
                 model_versions JSONB NOT NULL, explanation JSONB NOT NULL,
                 alerted_at TIMESTAMPTZ NOT NULL,
                 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                 PRIMARY KEY (account_id, tx_id))"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_alerts_risk_time ON alerts (risk_score DESC, alerted_at DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_scores_risk_time ON scores (risk_score DESC, scored_at DESC)"
        )
        connection.execute(
            """INSERT INTO scores (tx_id, account_id, risk_score, model_versions, scored_at)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (account_id, tx_id) DO UPDATE SET
                 risk_score = EXCLUDED.risk_score, model_versions = EXCLUDED.model_versions,
                 scored_at = EXCLUDED.scored_at, updated_at = now()""",
            (score["tx_id"], score["account_id"], score["risk_score"],
             json.dumps(score["model_versions"]), scored_at),
        )
        if alert is not None:
            connection.execute(
                """INSERT INTO alerts
                   (tx_id, account_id, risk_score, model_versions, explanation, alerted_at)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (account_id, tx_id) DO UPDATE SET
                     risk_score = EXCLUDED.risk_score, model_versions = EXCLUDED.model_versions,
                     explanation = EXCLUDED.explanation, alerted_at = EXCLUDED.alerted_at,
                     updated_at = now()""",
                (alert["tx_id"], alert["account_id"], alert["risk_score"],
                 json.dumps(alert["model_versions"]), json.dumps(alert["explanation"]), scored_at),
            )


def _delivery_error(errors: list[str], error: Any, _message: Any) -> None:
    if error is not None:
        errors.append(str(error))


def score_payload(payload: dict[str, Any], bundle: dict[str, Any], model_name: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Build contract-v1 score and optional alert messages from one C-06 feature record."""
    score, fired_rules, top_features = score_one_feature_message(
        payload["features"], bundle, model_name
    )
    message = {
        "account_id": payload["account_id"],
        "tx_id": payload["tx_id"],
        "risk_score": float(score),
        "model_versions": {model_name: str(bundle["version"])},
        "ts": payload["as_of"],
    }
    validate_score(message)
    threshold = float(bundle["thresholds"][model_name])
    alert = None
    # Chosen thresholds may be max(score)+1e-12 to encode the no-alert option. Treat that
    # representational epsilon as equality so an exactly-threshold rule score is not lost.
    if score + 1e-9 >= threshold:
        graph = {
            name: payload["features"][name]
            for name in (
                "graph_in_degree_7d", "graph_out_degree_7d",
                "graph_mutual_counterparties_7d", "graph_cycle_member_7d",
                "graph_reciprocity_7d", "graph_in_amount_7d_mad", "graph_out_amount_7d_mad",
                "graph_pagerank_7d", "graph_community_size_7d",
            )
            if name in payload["features"]
        }
        alert = {
            **message,
            "explanation": {
                "model": model_name,
                "threshold": threshold,
                "fired_rules": fired_rules,
                "top_features": top_features,
                "graph": graph or None,
                "message_fr": (
                    f"Score {model_name} de {score:.3f}, supérieur ou égal au seuil "
                    f"calibré {threshold:.3f}. Vérifier les opérations récentes du compte."
                ),
            },
        }
        validate_alert(alert)
    return message, alert


def run_consumer(config: dict[str, Any] | None = None) -> None:
    try:
        import joblib
        from confluent_kafka import Consumer, KafkaError, Producer
    except ImportError as exc:
        raise RuntimeError("Installez les extras `streaming` et `ml` pour lancer le scorer.") from exc

    config = config or load_config(
        os.environ.get("AML_SCORING_CONFIG", "config/scoring_baselines.yaml")
    )
    streaming = config["streaming"]
    model_name = streaming["operating_model"]
    seed = int(streaming["model_seed"])
    bundle_path = Path(config["artifact_dir"]) / f"aml_seed_{seed}.joblib"
    if not bundle_path.exists():
        raise FileNotFoundError(
            f"Modèle absent: {bundle_path}; lancer `python manage.py train-scoring` d'abord"
        )
    bundle = joblib.load(bundle_path)
    consumer = Consumer(
        {
            "bootstrap.servers": streaming["bootstrap_servers"],
            "group.id": streaming["consumer_group"],
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    producer = Producer({"bootstrap.servers": streaming["bootstrap_servers"], "enable.idempotence": True})
    consumer.subscribe([streaming["input_topic"]])
    LOG.info(
        "started input=%s scores=%s alerts=%s model=%s seed=%s threshold=%.6f",
        streaming["input_topic"], streaming["scores_topic"], streaming["alerts_topic"],
        model_name, seed, bundle["thresholds"][model_name],
    )
    try:
        while True:
            record = consumer.poll(float(streaming["poll_seconds"]))
            if record is None:
                producer.poll(0)
                continue
            if record.error():
                if record.error().code() == KafkaError._PARTITION_EOF:
                    continue
                raise RuntimeError(record.error())
            payload = json.loads(record.value().decode("utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("features"), dict):
                raise TypeError("invalid features message: expected C-06 object with features map")
            score, alert = score_payload(payload, bundle, model_name)
            key = f"{score['account_id']}:{score['tx_id']}".encode()
            callback_errors: list[str] = []

            producer.produce(
                streaming["scores_topic"], key=key,
                value=json.dumps(score, separators=(",", ":")).encode(),
                callback=partial(_delivery_error, callback_errors),
            )
            if alert is not None:
                producer.produce(
                    streaming["alerts_topic"], key=key,
                    value=json.dumps(alert, separators=(",", ":")).encode(),
                    callback=partial(_delivery_error, callback_errors),
                )
            _persist_result(score, alert)
            remaining = producer.flush(30)
            if callback_errors:
                raise RuntimeError(f"Kafka output delivery failed: {callback_errors}")
            if remaining:
                raise TimeoutError(f"{remaining} Kafka output messages were not delivered")
            consumer.commit(message=record, asynchronous=False)
            timestamp_type, published_at_ms = record.timestamp()
            publish_to_score_s = (
                max(0.0, time.time() - published_at_ms / 1000)
                if timestamp_type >= 0 and published_at_ms is not None
                else None
            )
            LOG.info(
                "scored account=%s tx=%s score=%.5f alert=%s publish_to_score_s=%s",
                score["account_id"], score["tx_id"], score["risk_score"], alert is not None,
                publish_to_score_s,
            )
    finally:
        consumer.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    run_consumer()
