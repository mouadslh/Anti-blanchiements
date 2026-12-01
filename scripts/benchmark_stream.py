"""Small end-to-end Kafka -> Spark -> scorer smoke benchmark (no labels or bulk dataset)."""

from __future__ import annotations

import argparse
import json
import math
import time
import uuid
from datetime import UTC, datetime, timedelta


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=600)
    parser.add_argument("--rate", type=int, default=100, help="transactions per second; maximum 500")
    parser.add_argument("--timeout-seconds", type=int, default=180)
    parser.add_argument("--bootstrap", default="localhost:9092")
    parser.add_argument("--input-topic", default="transactions")
    parser.add_argument("--output-topic", default="scores")
    args = parser.parse_args()
    if args.count < 1 or not 1 <= args.rate <= 500 or args.timeout_seconds < 1:
        parser.error("count and timeout must be positive; rate must be between 1 and 500")
    try:
        from confluent_kafka import Consumer, Producer
    except ImportError as exc:
        raise SystemExit("Installez `python -m pip install -e '.[streaming]'`.") from exc

    run_id = uuid.uuid4().hex[:10]
    tx_prefix = f"bench-{run_id}"
    consumer = Consumer({
        "bootstrap.servers": args.bootstrap,
        "group.id": f"aml-benchmark-{run_id}",
        "auto.offset.reset": "latest",
        "enable.auto.commit": False,
    })
    consumer.subscribe([args.output_topic])
    # Force partition assignment before producing so old score messages are never counted.
    consumer.poll(1.0)
    producer = Producer({"bootstrap.servers": args.bootstrap, "enable.idempotence": True})
    published_at: dict[str, float] = {}
    latencies: list[float] = []
    received: set[str] = set()
    errors: list[str] = []
    start = time.perf_counter()
    event_origin = datetime(2027, 4, 2, tzinfo=UTC)

    def delivered(tx_id: str):
        def callback(error, _message):
            if error is not None:
                errors.append(str(error))
            else:
                published_at[tx_id] = time.perf_counter()
        return callback

    for index in range(args.count):
        tx_id = f"{tx_prefix}-{index:06d}"
        timestamp = (event_origin + timedelta(seconds=index / args.rate)).isoformat().replace("+00:00", "Z")
        transaction = {
            "tx_id": tx_id,
            "timestamp": timestamp,
            "source_account_id": f"acct-{index % 100 + 1:06d}",
            "target_account_id": f"ext-{tx_prefix}",
            "amount": 500 + (index % 19) * 125,
            "currency": "MAD",
            "channel": "transfer",
            "source_customer_type": "salaried",
            "city": "Casablanca",
        }
        producer.produce(
            args.input_topic,
            key=transaction["source_account_id"].encode(),
            value=json.dumps(transaction, separators=(",", ":")).encode(),
            callback=delivered(tx_id),
        )
        producer.poll(0)
        target_time = start + (index + 1) / args.rate
        wait = target_time - time.perf_counter()
        if wait > 0:
            time.sleep(wait)
    remaining = producer.flush(30)
    if remaining or errors:
        raise RuntimeError(f"Kafka producer delivery failed: remaining={remaining}, errors={errors[:3]}")

    deadline = time.perf_counter() + args.timeout_seconds
    while len(received) < args.count and time.perf_counter() < deadline:
        message = consumer.poll(1.0)
        if message is None:
            continue
        if message.error():
            raise RuntimeError(str(message.error()))
        score = json.loads(message.value().decode("utf-8"))
        tx_id = score.get("tx_id")
        if tx_id in published_at and tx_id not in received:
            received.add(tx_id)
            latencies.append(max(0.0, time.perf_counter() - published_at[tx_id]))
    consumer.close()
    elapsed = time.perf_counter() - start
    ordered = sorted(latencies)

    def percentile(values: list[float], fraction: float) -> float | None:
        if not values:
            return None
        return values[min(len(values) - 1, math.ceil(fraction * len(values)) - 1)]

    result = {
        "run_id": run_id,
        "transactions_requested": args.count,
        "transactions_per_second_requested": args.rate,
        "scores_received": len(received),
        "score_coverage": len(received) / args.count,
        "elapsed_seconds": round(elapsed, 3),
        "end_to_end_throughput_scores_per_second": round(len(received) / elapsed, 3),
        "latency_seconds_p50": percentile(ordered, 0.50),
        "latency_seconds_p95": percentile(ordered, 0.95),
        "missing_scores": args.count - len(received),
        "scope": "smoke benchmark only; one short run, not the 10-minute x 3 final protocol",
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if len(received) == args.count else 2


if __name__ == "__main__":
    raise SystemExit(main())
