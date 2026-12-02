"""Replay only generated AML scenario transactions to a test Kafka topic."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aml.common.schemas import validate_transaction


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=44)
    parser.add_argument("--topic")
    parser.add_argument("--dry-run", action="store_true", help="Inspect the selected events without publishing")
    parser.add_argument("--rate", type=int, default=100, help="Messages per second (1–500)")
    parser.add_argument("--bootstrap", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"))
    args = parser.parse_args()
    if not 1 <= args.rate <= 500:
        parser.error("--rate must be between 1 and 500")

    dataset_path = ROOT / "data" / "transactions" / f"dataset-light-seed{args.seed}.csv"
    labels_path = ROOT / "data" / "labels" / f"labels-light-seed{args.seed}.csv"
    if not dataset_path.exists() or not labels_path.exists():
        parser.error(f"Génère d’abord le profil light seed {args.seed} avec `python manage.py simulate`.")

    with labels_path.open(encoding="utf-8", newline="") as handle:
        labels = list(csv.DictReader(handle))
    transaction_ids = {row["tx_id"] for row in labels if row.get("tx_id")}
    scenario_by_tx = {
        row["tx_id"]: row["scenario"] for row in labels if row.get("tx_id")
    }
    transactions: list[dict[str, object]] = []
    with dataset_path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["tx_id"] not in transaction_ids:
                continue
            event: dict[str, object] = {
                **row,
                "amount": float(row["amount"]),
            }
            validate_transaction(event)
            transactions.append(event)
    if not transactions:
        parser.error("Aucune transaction de scénario ne correspond aux labels générés.")

    counts = Counter(scenario_by_tx[str(event["tx_id"])] for event in transactions)
    topic = args.topic or f"aml-light-seed-{args.seed}-transactions"
    if args.dry_run:
        print(json.dumps({
            "topic": topic,
            "profile": "light",
            "seed": args.seed,
            "transactions_selected": len(transactions),
            "scenarios": dict(sorted(counts.items())),
            "source": str(dataset_path.relative_to(ROOT)),
        }, indent=2, ensure_ascii=False))
        return 0

    try:
        from confluent_kafka import Producer
    except ImportError:
        parser.error("Installe `python -m pip install -e '.[streaming]'` pour rejouer vers Kafka.")

    producer = Producer({"bootstrap.servers": args.bootstrap, "enable.idempotence": True})
    errors: list[str] = []
    start = time.perf_counter()
    for index, event in enumerate(transactions):
        producer.produce(
            topic,
            key=str(event["source_account_id"]).encode(),
            value=json.dumps(event, separators=(",", ":")).encode(),
            callback=lambda error, _message: errors.append(str(error)) if error else None,
        )
        producer.poll(0)
        target = start + (index + 1) / args.rate
        delay = target - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
    remaining = producer.flush(30)
    if errors or remaining:
        raise RuntimeError(f"Échec de publication Kafka: remaining={remaining}, errors={errors[:3]}")

    print(json.dumps({
        "topic": topic,
        "profile": "light",
        "seed": args.seed,
        "transactions_published": len(transactions),
        "rate": args.rate,
        "scenarios": dict(sorted(counts.items())),
        "elapsed_seconds": round(time.perf_counter() - start, 2),
        "source": str(dataset_path.relative_to(ROOT)),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
